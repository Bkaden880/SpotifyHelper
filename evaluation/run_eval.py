"""Evaluate playlist generation on the 60-prompt test set, against Spotify-search baselines.

Run from the project folder (uses the same .env / sign-in as the app):

    python evaluation/run_eval.py                 # all 60 prompts
    python evaluation/run_eval.py --set literal   # one set
    python evaluation/run_eval.py --limit 5       # a quick trial
    python evaluation/run_eval.py --report-only   # rebuild the report from saved results

Results are appended to evaluation/results/results.jsonl, one line per prompt, and prompts
already there are skipped, so an interrupted run resumes where it stopped. Delete the file
to start over.

Systems compared, each asked for COUNT tracks:
  taste_studio     the app's propose -> verify -> review pipeline (song_matcher.find_songs)
  track_search     baseline: Spotify track search with the prompt text as keywords
  user_playlist    baseline from the proposal: the first user playlist Spotify returns for the
                   prompt text, first COUNT tracks (may be unavailable to development-mode apps)

Metrics per playlist:
  violation_rate   share of tracks that break a literal constraint (year, length, artist),
                   checked against Spotify metadata, not the model's word
  judge_score      1-10 fit to the prompt, scored blind by an LLM judge
  unique_artists   number of distinct primary artists (diversity)
  tokens           LLM tokens used to build the playlist (taste_studio only; judge excluded)
"""

import argparse
import csv
import json
import os
import re
import sys
import time
from pathlib import Path
from statistics import mean
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import ai_service  # noqa: E402
from song_matcher import _artist_tokens, find_songs  # noqa: E402
from spotify_service import SpotifyRateLimited, get_client, get_listening_data, search_tracks  # noqa: E402

HERE = Path(__file__).resolve().parent
RESULTS_DIR = HERE / "results"
RESULTS = RESULTS_DIR / "results.jsonl"
COUNT = 10
SYSTEMS = ("taste_studio", "track_search", "user_playlist")


# ---------- literal constraint checks ----------

def _year(track: dict[str, Any]) -> int | None:
    y = (track.get("release_date") or "")[:4]
    return int(y) if y.isdigit() else None


def violations(track: dict[str, Any], c: dict[str, Any]) -> list[str]:
    """The literal constraints this track breaks, by Spotify metadata."""
    broken = []
    year = _year(track)
    if year is not None:
        if "year_min" in c and year < c["year_min"]:
            broken.append(f"year {year} < {c['year_min']}")
        if "year_max" in c and year > c["year_max"]:
            broken.append(f"year {year} > {c['year_max']}")
    minutes = (track.get("duration_ms") or 0) / 60000
    if minutes:
        if "max_minutes" in c and minutes > c["max_minutes"]:
            broken.append(f"{minutes:.1f} min > {c['max_minutes']}")
        if "min_minutes" in c and minutes < c["min_minutes"]:
            broken.append(f"{minutes:.1f} min < {c['min_minutes']}")
    if "artist" in c:
        wanted = _artist_tokens(c["artist"])
        if not any(wanted <= _artist_tokens(a) for a in track["artists"]):
            broken.append(f"artist is not {c['artist']}")
    return broken


def score_literal(tracks: list[dict[str, Any]], c: dict[str, Any]) -> dict[str, Any]:
    if not c or not tracks:
        return {"violation_rate": None, "violating": []}
    bad = [
        {"track": f"{t['name']} - {', '.join(t['artists'])}", "why": v}
        for t in tracks
        if (v := violations(t, c))
    ]
    return {"violation_rate": len(bad) / len(tracks), "violating": bad}


# ---------- baselines ----------

def baseline_track_search(sp: Any, prompt: str) -> list[dict[str, Any]]:
    return search_tracks(sp, prompt, limit=COUNT)


def baseline_user_playlist(sp: Any, prompt: str) -> tuple[list[dict[str, Any]], str | None]:
    """Tracks of the first readable user playlist matching the prompt, or ([], reason)."""
    results = sp.search(q=prompt, type="playlist", limit=5)
    last_error = "no playlists found"
    for playlist in (results.get("playlists") or {}).get("items") or []:
        if not playlist:
            continue
        try:
            page = sp.playlist_items(playlist["id"], limit=50)
        except Exception as exc:  # development-mode apps often can't read others' playlists
            last_error = f"playlist not readable: {getattr(exc, 'http_status', '')} {exc}".strip()
            continue
        tracks = []
        for item in page.get("items", []):
            t = item.get("item") or item.get("track")
            if not t or t.get("type") != "track":
                continue
            tracks.append({
                "id": t.get("id"),
                "name": t.get("name", ""),
                "artists": [a.get("name", "") for a in t.get("artists", [])],
                "release_date": (t.get("album") or {}).get("release_date", ""),
                "duration_ms": t.get("duration_ms"),
            })
            if len(tracks) >= COUNT:
                break
        if tracks:
            return tracks, None
    return [], last_error


# ---------- LLM judge ----------

def judge(prompt: str, tracks: list[dict[str, Any]], model: str | None) -> int | None:
    """Blind 1-10 fit score. The judge doesn't know which system made the list."""
    if not tracks:
        return None
    listing = "\n".join(f"- {t['name']} | {', '.join(t['artists'])} | {_year(t) or '?'}" for t in tracks)
    old = os.environ.get("GROQ_MODEL")
    if model:
        os.environ["GROQ_MODEL"] = model
    try:
        text = ai_service.complete(
            "You rate how well a playlist fits a request, from your knowledge of the songs. "
            "Consider mood, sound, theme and any stated era, length or artist. 10 = every song "
            "clearly fits; 1 = none do. Judge fit only, not your taste. Reply with one line: "
            "SCORE: <integer 1-10>",
            f"Request: {prompt}\n\nPlaylist:\n{listing}",
            max_tokens=2000,
        )
    finally:
        if model:
            if old is None:
                os.environ.pop("GROQ_MODEL", None)
            else:
                os.environ["GROQ_MODEL"] = old
    m = re.search(r"SCORE:\s*(\d+)", text)
    return max(1, min(10, int(m.group(1)))) if m else None


def unique_artists(tracks: list[dict[str, Any]]) -> int:
    return len({" ".join(sorted(_artist_tokens(t["artists"][0]))) for t in tracks if t["artists"]})


def slim(tracks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    keep = ("name", "artists", "release_date", "duration_ms")
    return [{k: t.get(k) for k in keep} for t in tracks]


# ---------- one prompt ----------

def run_case(sp: Any, data: dict[str, Any], case: dict[str, Any], judge_model: str | None,
             baselines: bool) -> dict[str, Any]:
    prompt, c = case["prompt"], case["constraints"]
    row: dict[str, Any] = {"id": case["id"], "set": case["set"], "prompt": prompt, "constraints": c}

    before = dict(ai_service.TOKEN_USAGE)
    start = time.time()
    tracks, error = find_songs(sp, prompt, data, COUNT)
    tokens = sum(ai_service.TOKEN_USAGE[k] - before[k] for k in ("prompt", "completion"))
    row["taste_studio"] = {
        "tracks": slim(tracks), "error": error, "seconds": round(time.time() - start, 1),
        "tokens": tokens, "llm_calls": ai_service.TOKEN_USAGE["calls"] - before["calls"],
    }

    if baselines:
        try:
            row["track_search"] = {"tracks": slim(baseline_track_search(sp, prompt)), "error": None}
        except SpotifyRateLimited:
            raise
        except Exception as exc:
            row["track_search"] = {"tracks": [], "error": str(exc)}
        try:
            pl, err = baseline_user_playlist(sp, prompt)
            row["user_playlist"] = {"tracks": slim(pl), "error": err}
        except Exception as exc:
            row["user_playlist"] = {"tracks": [], "error": str(exc)}

    for system in SYSTEMS:
        if system not in row:
            continue
        r = row[system]
        r["count"] = len(r["tracks"])
        r["unique_artists"] = unique_artists(r["tracks"])
        r.update(score_literal(r["tracks"], c))
        try:
            r["judge_score"] = judge(prompt, r["tracks"], judge_model)
        except Exception as exc:
            r["judge_score"], r["judge_error"] = None, str(exc)
    return row


# ---------- report ----------

def _avg(values: list[float | None]) -> float | None:
    vals = [v for v in values if v is not None]
    return mean(vals) if vals else None


def _fmt(v: float | None, pct: bool = False) -> str:
    if v is None:
        return "n/a"
    return f"{v * 100:.1f}%" if pct else f"{v:.2f}"


def write_report(rows: list[dict[str, Any]]) -> None:
    lines = [
        "# Evaluation results", "",
        f"{len(rows)} prompts, {COUNT} tracks requested per playlist. "
        f"Model: `{os.getenv('GROQ_MODEL', ai_service.DEFAULT_MODEL)}`.", "",
        "Lower violation rate is better; higher judge score (1-10) and unique artists are better.", "",
    ]
    for scope in ("all", "literal", "abstract", "mixed"):
        subset = [r for r in rows if scope == "all" or r["set"] == scope]
        if not subset:
            continue
        lines += [f"## {scope.capitalize()} ({len(subset)} prompts)", "",
                  "| System | Avg tracks | Literal violation rate | Judge score | Unique artists | Avg tokens | Avg seconds |",
                  "|---|---|---|---|---|---|---|"]
        for system in SYSTEMS:
            rs = [r[system] for r in subset if system in r]
            if not rs:
                continue
            lines.append(
                f"| {system} | {_fmt(_avg([x['count'] for x in rs]))} "
                f"| {_fmt(_avg([x['violation_rate'] for x in rs]), pct=True)} "
                f"| {_fmt(_avg([x.get('judge_score') for x in rs]))} "
                f"| {_fmt(_avg([x['unique_artists'] for x in rs if x['count']]))} "
                f"| {_fmt(_avg([x.get('tokens') for x in rs]))} "
                f"| {_fmt(_avg([x.get('seconds') for x in rs]))} |"
            )
        lines.append("")

    unavailable = sum(1 for r in rows if "user_playlist" in r and not r["user_playlist"]["tracks"])
    if unavailable:
        lines += [f"user_playlist baseline had no readable playlist for {unavailable} prompts "
                  "(those count as n/a, not zero).", ""]

    lines += ["## Literal violations (taste_studio)", ""]
    for r in rows:
        for v in r["taste_studio"].get("violating", []):
            lines.append(f"- **{r['id']}** {r['prompt']}: {v['track']} ({'; '.join(v['why'])})")
    short = [r for r in rows if r["taste_studio"]["count"] < COUNT]
    lines += ["", "## Short playlists (taste_studio returned fewer than requested)", ""]
    lines += [f"- **{r['id']}** {r['prompt']}: {r['taste_studio']['count']} tracks"
              + (f" (error: {r['taste_studio']['error']})" if r['taste_studio']['error'] else "")
              for r in short] or ["- none"]
    (RESULTS_DIR / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    with open(RESULTS_DIR / "playlists.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "set", "prompt", "system", "judge_score", "manual_score_1_10",
                    "violation_rate", "unique_artists", "tokens", "tracks"])
        for r in rows:
            for system in SYSTEMS:
                if system not in r:
                    continue
                x = r[system]
                w.writerow([r["id"], r["set"], r["prompt"], system, x.get("judge_score"), "",
                            x["violation_rate"], x["unique_artists"], x.get("tokens", ""),
                            " / ".join(f"{t['name']} - {', '.join(t['artists'])}" for t in x["tracks"])])


def load_rows() -> list[dict[str, Any]]:
    if not RESULTS.exists():
        return []
    return [json.loads(line) for line in RESULTS.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=("literal", "abstract", "mixed"))
    ap.add_argument("--limit", type=int, help="run at most this many new prompts")
    ap.add_argument("--delay", type=float, default=20, help="seconds between prompts (Spotify rate limits)")
    ap.add_argument("--judge-model", help="Groq model for the judge (default: same as GROQ_MODEL)")
    ap.add_argument("--no-baselines", action="store_true")
    ap.add_argument("--report-only", action="store_true")
    args = ap.parse_args()

    RESULTS_DIR.mkdir(exist_ok=True)
    if args.report_only:
        write_report(load_rows())
        print(f"Report written to {RESULTS_DIR / 'summary.md'}")
        return

    cases = json.loads((HERE / "prompts.json").read_text(encoding="utf-8"))
    done = {r["id"] for r in load_rows()}
    todo = [c for c in cases if c["id"] not in done and (not args.set or c["set"] == args.set)]
    if args.limit:
        todo = todo[: args.limit]
    print(f"{len(done)} already done, {len(todo)} to run.")

    sp = get_client()
    if sp is None:
        sys.exit("Not signed in to Spotify. Start the app and sign in, or set SPOTIFY_REFRESH_TOKEN.")
    data = get_listening_data(sp)

    for i, case in enumerate(todo, 1):
        print(f"[{i}/{len(todo)}] {case['id']} {case['prompt']}", flush=True)
        try:
            row = run_case(sp, data, case, args.judge_model, not args.no_baselines)
        except SpotifyRateLimited as exc:
            print(f"Stopping: {exc} Re-run later to resume.")
            break
        with open(RESULTS, "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
        ts = row["taste_studio"]
        print(f"    {ts['count']} tracks, judge {ts['judge_score']}, violations {ts['violation_rate']}, "
              f"{ts['tokens']} tokens", flush=True)
        if ts["error"] and "rate-limit" in ts["error"]:
            print("Stopping: Spotify rate limit. Re-run later to resume.")
            break
        if i < len(todo):
            time.sleep(args.delay)

    write_report(load_rows())
    print(f"Report written to {RESULTS_DIR / 'summary.md'}")


if __name__ == "__main__":
    main()
