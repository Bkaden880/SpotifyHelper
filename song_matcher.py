"""Playlist generation: the model proposes songs, Spotify verifies they exist, the model reviews fit."""

import re
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from typing import Any

from ai_service import propose_songs, review_songs
from spotify_service import SpotifyRateLimited, search_tracks

MAX_ROUNDS = 3
SEARCH_WORKERS = 2  # kept low on purpose: bursts of searches get the app rate-limited for hours
MAX_YEAR_DRIFT = 15  # years between the model's stated year and the closest Spotify version
MAX_PER_ARTIST = 2  # preferred cap; relaxed at the end if the playlist would otherwise be short

Track = dict[str, Any]


def _norm(text: str) -> str:
    text = text.casefold()
    text = re.sub(r"\(.*?\)|\[.*?\]", "", text)  # (feat. X), [Remastered]
    text = re.sub(r"\s-\s.*$", "", text)  # " - Remastered 2011"
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", "", text)).strip()


def _artist_tokens(name: str) -> set[str]:
    return set(_norm(name).split()) - {"the"}


def _artist_key(track: Track) -> str:
    return " ".join(sorted(_artist_tokens(track["artists"][0]))) if track["artists"] else ""


def _song_key(track: Track) -> tuple[str, str]:
    """Identifies a song across releases (album, single, remaster)."""
    return _norm(track["name"]), _artist_key(track)


def _is_match(track: Track, title: str, artist: str) -> bool:
    if SequenceMatcher(None, _norm(track["name"]), _norm(title)).ratio() < 0.9:
        return False
    wanted = _artist_tokens(artist)
    return bool(wanted) and any(
        found and (wanted <= found or found <= wanted)
        for found in map(_artist_tokens, track["artists"])
    )


def _year(track: Track) -> int | None:
    release = (track.get("release_date") or "")[:4]
    return int(release) if release.isdigit() else None


def _verify(sp: Any, song: dict[str, Any]) -> Track | None:
    """Return the Spotify track matching a proposed song, or None if it can't be verified.

    Among matching versions, picks the one released closest to the stated year, and rejects
    the song if even that is far off (e.g. only a modern namesake exists).
    """
    title = song["title"].replace('"', "")
    artist = song["artist"].replace('"', "")
    matches: list[Track] = []
    for query in (f'track:"{title}" artist:"{artist}"', f"{title} {artist}"):
        matches = [
            t for t in search_tracks(sp, query, limit=10)
            if t.get("id") and t.get("uri") and _is_match(t, title, artist)
        ]
        if matches:
            break
    if not matches:
        return None
    wanted_year = song.get("year")
    dated = [(abs(y - wanted_year), t) for t in matches if wanted_year and (y := _year(t)) is not None]
    if not dated:
        return matches[0]
    distance, best = min(dated, key=lambda pair: pair[0])
    return best if distance <= MAX_YEAR_DRIFT else None


def _verify_all(sp: Any, songs: list[dict[str, Any]]) -> tuple[list[Track], str | None]:
    """Verify songs in parallel. One failed lookup loses that song, not the whole batch.

    A Spotify rate limit is the exception: every further search would fail too, so it propagates.
    """

    def attempt(song: dict[str, Any]) -> tuple[Track | None, str | None]:
        try:
            return _verify(sp, song), None
        except SpotifyRateLimited:
            raise
        except Exception as exc:
            return None, str(exc)

    with ThreadPoolExecutor(max_workers=SEARCH_WORKERS) as pool:
        results = list(pool.map(attempt, songs))
    errors = [error for _, error in results if error]
    return [track for track, _ in results if track], (errors[0] if errors else None)


def _review(request: str, tracks: list[Track]) -> list[Track]:
    """Drop tracks the model judges off-request. If the review itself fails, keep everything."""
    try:
        rejected = review_songs(request, tracks)
    except Exception:
        return tracks
    return [track for index, track in enumerate(tracks) if index not in rejected]


def find_songs(
    sp: Any,
    request: str,
    listening_data: dict[str, Any],
    count: int,
    exclude: list[Track] | None = None,
    on_progress: Callable[[int, list[Track]], None] | None = None,
) -> tuple[list[Track], str | None]:
    """Return (tracks, error). `error` is set only when the result is shorter than `count`."""
    found: list[Track] = []
    overflow: list[Track] = []  # good tracks held back by the per-artist cap
    per_artist: Counter[str] = Counter()
    seen_ids = {t["id"] for t in exclude or [] if t.get("id")}
    seen_songs = {_song_key(t) for t in exclude or []}
    proposed: list[str] = []
    last_error: str | None = None

    for round_number in range(1, MAX_ROUNDS + 1):
        if len(found) >= count:
            break
        if on_progress:
            on_progress(round_number, found.copy())
        needed = count - len(found)
        try:
            songs = propose_songs(request, listening_data, min(max(needed * 2, needed + 4), 40), proposed[-100:])
        except Exception as exc:
            last_error = str(exc)
            continue
        proposed.extend(f'{s["title"]} — {s["artist"]}' for s in songs)
        try:
            verified, last_error = _verify_all(sp, songs)
        except SpotifyRateLimited as exc:
            last_error = str(exc)
            break

        fresh: list[Track] = []
        for track in verified:
            if track["id"] not in seen_ids and _song_key(track) not in seen_songs:
                seen_ids.add(track["id"])
                seen_songs.add(_song_key(track))
                fresh.append(track)

        added = 0
        for track in _review(request, fresh):
            artist = _artist_key(track)
            if per_artist[artist] >= MAX_PER_ARTIST:
                overflow.append(track)
            elif len(found) < count:
                per_artist[artist] += 1
                found.append(track)
                added += 1
        # The request is probably about one artist: more rounds won't add variety.
        if not added and len(found) + len(overflow) >= count:
            break

    found.extend(overflow[: count - len(found)])
    if on_progress:
        on_progress(MAX_ROUNDS, found.copy())
    return found, (last_error if len(found) < count else None)


def find_related_songs(
    sp: Any,
    seed_track: Track,
    listening_data: dict[str, Any],
    count: int,
) -> list[Track]:
    """Songs related to the seed alone. The listener's taste and history are deliberately ignored,
    so the same seed gets the same kind of recommendations for anyone.
    `listening_data` is accepted for a uniform call signature but not used."""
    del listening_data
    seed = f'{seed_track["name"]} by {", ".join(seed_track["artists"])}'
    tracks, error = find_songs(
        sp,
        f"Songs related to {seed}: similar sound, mood, genre and era, adjacent artists from the "
        "same scene. Base this only on the seed song. Do not suggest the seed song itself.",
        {},  # no taste context
        count,
        exclude=[seed_track],
    )
    if error and not tracks:
        raise RuntimeError(error)
    return tracks
