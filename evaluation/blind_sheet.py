"""Blind manual rating of the evaluation playlists.

    python evaluation/blind_sheet.py make    # writes results/blind_rating.csv
    (open it in Excel, fill in your_score_1_10 for each row, save as CSV)
    python evaluation/blind_sheet.py score   # writes results/manual_scores.md

Each prompt's playlists appear as lists A, B, C in a random order, so you can't tell which
system made which. The answer key is kept in results/blind_key.json; don't open it until
you've finished rating. Running `make` again adds new prompts and keeps your scores.
"""

import csv
import json
import random
import sys
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
RESULTS_DIR = HERE / "results"
RESULTS = RESULTS_DIR / "results.jsonl"
SHEET = RESULTS_DIR / "blind_rating.csv"
KEY = RESULTS_DIR / "blind_key.json"
SYSTEMS = ("taste_studio", "track_search", "user_playlist")
FIELDS = ["id", "set", "prompt", "list", "tracks", "your_score_1_10"]


def _rows() -> list[dict]:
    return [json.loads(line) for line in RESULTS.read_text(encoding="utf-8").splitlines() if line.strip()]


def _read_sheet() -> list[dict]:
    if not SHEET.exists():
        return []
    with open(SHEET, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def make() -> None:
    key = json.loads(KEY.read_text(encoding="utf-8")) if KEY.exists() else {}
    sheet = _read_sheet()
    rng = random.Random()
    added = 0
    for r in _rows():
        if r["id"] in key:
            continue
        systems = [s for s in SYSTEMS if s in r and r[s]["tracks"]]
        rng.shuffle(systems)
        key[r["id"]] = {}
        for label, system in zip("ABC", systems):
            key[r["id"]][label] = system
            tracks = r[system]["tracks"]
            sheet.append({
                "id": r["id"], "set": r["set"], "prompt": r["prompt"], "list": label,
                "tracks": "\n".join(f"{t['name']} - {', '.join(t['artists'])}" for t in tracks),
                "your_score_1_10": "",
            })
        added += 1
    with open(SHEET, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(sheet)
    KEY.write_text(json.dumps(key, indent=1), encoding="utf-8")
    print(f"Added {added} prompts. Rate the lists in {SHEET}")


def _pearson(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 3:
        return None
    mx, my = mean(xs), mean(ys)
    sx = sum((x - mx) ** 2 for x in xs) ** 0.5
    sy = sum((y - my) ** 2 for y in ys) ** 0.5
    return None if not sx or not sy else sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy)


def score() -> None:
    key = json.loads(KEY.read_text(encoding="utf-8"))
    judged = {(r["id"], s): r[s].get("judge_score") for r in _rows() for s in SYSTEMS if s in r}
    rated = []  # (set, system, manual, judge)
    for row in _read_sheet():
        value = row["your_score_1_10"].strip()
        if not value:
            continue
        system = key[row["id"]][row["list"]]
        rated.append((row["set"], system, float(value), judged.get((row["id"], system))))
    if not rated:
        sys.exit("No scores filled in yet.")

    lines = ["# Manual (blind) ratings", "", f"{len(rated)} playlists rated, 1-10.", "",
             "| Set | " + " | ".join(SYSTEMS) + " |", "|---|" + "---|" * len(SYSTEMS)]
    for scope in ("all", "literal", "abstract", "mixed"):
        cells = []
        for system in SYSTEMS:
            vals = [m for s, sysname, m, _ in rated if sysname == system and scope in ("all", s)]
            cells.append(f"{mean(vals):.2f} (n={len(vals)})" if vals else "n/a")
        lines.append(f"| {scope} | " + " | ".join(cells) + " |")
    pairs = [(m, j) for _, _, m, j in rated if j is not None]
    r = _pearson([m for m, _ in pairs], [j for _, j in pairs])
    gap = mean(abs(m - j) for m, j in pairs) if pairs else None
    lines += ["", "## Agreement with the LLM judge", "",
              f"- Pearson correlation: {r:.2f}" if r is not None else "- Pearson correlation: n/a (too few or constant scores)",
              f"- Mean absolute difference: {gap:.2f} points" if gap is not None else "",
              f"- Pairs compared: {len(pairs)}"]
    (RESULTS_DIR / "manual_scores.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    {"make": make, "score": score}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: sys.exit(__doc__))()
