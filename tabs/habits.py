from collections import Counter
from datetime import datetime
from html import escape
from typing import Any

import streamlit as st



def _image(item: dict[str, Any]) -> str:
    images = (item.get("album") or item).get("images") or []
    return images[-1]["url"] if images else ""  # smallest image


def _bars(rows: list[tuple[str, int]]) -> str:
    """Horizontal bars: label, bar, count."""
    if not rows:
        return '<div class="empty">Not enough data.</div>'
    top = max(count for _, count in rows) or 1
    items = "".join(
        f'<div class="hbar"><div class="lbl">{escape(label)}</div>'
        f'<div class="track"><span style="width:{count / top * 100:.0f}%"></span></div>'
        f'<div class="cnt">{count}</div></div>'
        for label, count in rows
    )
    return f'<div class="hbars">{items}</div>'


def _columns(rows: list[tuple[str, int]], label_every: int = 1) -> str:
    """Vertical columns: bar above label (label shown on every Nth column; tooltip on all)."""
    if not rows or not any(count for _, count in rows):
        return '<div class="empty">Not enough data.</div>'
    top = max(count for _, count in rows) or 1
    items = "".join(
        f'<div class="col" title="{escape(label)}: {count}"><div class="fill" style="height:{count / top * 100:.0f}%"></div>'
        f'<div class="lbl">{escape(label) if i % label_every == 0 else "&nbsp;"}</div></div>'
        for i, (label, count) in enumerate(rows)
    )
    return f'<div class="cols">{items}</div>'


def _artist_grid(artists: list[dict[str, Any]], genre_of: dict[str, str]) -> str:
    cards = []
    for rank, artist in enumerate(artists[:10], 1):
        cards.append(
            f'<div class="tile"><div class="rank">{rank:02d}</div>'
            f'<img src="{escape(_image(artist))}" alt=""><div class="name">{escape(artist["name"])}</div>'
            f'<div class="sub">{escape(genre_of.get(artist["name"], ""))}</div></div>'
        )
    return f'<div class="artist-grid">{"".join(cards)}</div>'


def _duration(ms: int) -> str:
    return f"{ms // 60000}:{ms // 1000 % 60:02d}"


def _track_rows(tracks: list[dict[str, Any]]) -> str:
    rows = []
    for rank, track in enumerate(tracks[:15], 1):
        rows.append(
            f'<div class="row"><div class="rank">{rank:02d}</div><img src="{escape(_image(track))}" alt="">'
            f'<div class="meta"><div class="name">{escape(track["name"])}</div>'
            f'<div class="sub">{escape(", ".join(a["name"] for a in track["artists"]))}</div></div>'
            f'<div class="dur">{_duration(track.get("duration_ms") or 0)}</div></div>'
        )
    return f'<div class="track-list">{"".join(rows)}</div>'


def render(spotify: Any, data: dict[str, Any]) -> None:
    tracks, artists, recent = data["top_tracks"], data["top_artists"], data["recent_tracks"]

    artist_genres = data.get("artist_genres", {})
    genres = Counter(g for names in artist_genres.values() for g in names)
    years = [
        int(t["album"]["release_date"][:4])
        for t in tracks
        if (t.get("album") or {}).get("release_date", "")[:4].isdigit()
    ]
    lengths = [t["duration_ms"] for t in tracks if t.get("duration_ms")]
    stats = [
        ("Top genre", genres.most_common(1)[0][0].title() if genres else "n/a"),
        ("Avg track length", _duration(sum(lengths) // len(lengths)) if lengths else "n/a"),
        ("Median release", str(sorted(years)[len(years) // 2]) if years else "n/a"),
        ("Artists in rotation", str(len({a["name"] for item in recent for a in item["track"]["artists"]}))),
    ]
    st.markdown(
        '<div class="stats">'
        + "".join(
            f'<div class="stat"><div class="label">{label}</div><div class="value">{escape(value)}</div></div>'
            for label, value in stats
        )
        + "</div>",
        unsafe_allow_html=True,
    )
    if data.get("artist_genres_error"):
        st.caption(f"Genre tagging failed: {data['artist_genres_error']}")

    st.subheader("Top artists")
    if artists:
        first_genre = {n: g[0] for n, g in artist_genres.items() if g}
        st.markdown(_artist_grid(artists, first_genre), unsafe_allow_html=True)
    else:
        st.info("No top artist data yet.")

    left, right = st.columns(2)
    with left:
        st.subheader("Genres")
        st.markdown(_bars([(g.title(), n) for g, n in genres.most_common(8)]), unsafe_allow_html=True)
    with right:
        st.subheader("Decades")
        decades = Counter(f"{y // 10 * 10}s" for y in years)
        st.markdown(_columns(sorted(decades.items())), unsafe_allow_html=True)

    st.subheader("When you listen")
    hours: Counter[int] = Counter()
    for item in recent:
        try:
            played = datetime.fromisoformat(item["played_at"].replace("Z", "+00:00"))
            hours[played.astimezone().hour] += 1
        except (KeyError, ValueError):
            pass
    hour_rows = [(f"{h % 12 or 12} {'AM' if h < 12 else 'PM'}", hours.get(h, 0)) for h in range(24)]
    st.markdown(_columns(hour_rows, label_every=3), unsafe_allow_html=True)
    st.caption("Based on your last 50 plays.")

    st.subheader("Top tracks")
    if tracks:
        st.markdown(_track_rows(tracks), unsafe_allow_html=True)
    else:
        st.info("No top track data yet.")
