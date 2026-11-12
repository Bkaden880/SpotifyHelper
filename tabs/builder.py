from typing import Any

import streamlit as st

from song_matcher import find_songs
from spotify_service import create_playlist


def render(spotify: Any, data: dict[str, Any]) -> None:
    state = st.session_state
    st.subheader("Build a playlist")
    st.caption("Every track is checked against Spotify, then reviewed against your theme.")
    theme = st.text_input("Theme", placeholder="Late-night focus with warm, mellow sounds").strip()
    name = st.text_input("Name", value=f"{data['profile'].get('display_name', 'My')} mix").strip()
    count = int(st.number_input("Number of songs", min_value=1, max_value=30, value=5, step=1))

    if st.button("Generate", disabled=not theme):
        state.pop("saved_playlist_url", None)
        with st.status("Working...", expanded=True) as status:
            tracks, error = find_songs(
                spotify,
                theme,
                data,
                count,
                on_progress=lambda round_number, found: status.update(
                    label=f"Round {round_number}: {len(found)} of {count} tracks found"
                ),
            )
            status.update(label=f"Found {len(tracks)} tracks", state="complete")
        state.playlist_result = {"theme": theme, "count": count, "tracks": tracks, "error": error}

    result = state.get("playlist_result")
    if not result or result["theme"] != theme or result["count"] != count:
        return
    tracks = result["tracks"]
    if result["error"]:
        st.error(f"Playlist generation failed: {result['error']}")
    if not tracks:
        if not result["error"]:
            st.warning("Nothing matched. Try a broader theme, or name artists, genres or years.")
        return

    st.caption(f"{len(tracks)} of {count} tracks found")
    st.write("\n".join(f"{i}. {t['name']} · {', '.join(t['artists'])}" for i, t in enumerate(tracks, 1)))
    if len(tracks) < count and not result["error"]:
        st.warning("Fewer tracks fit than requested. Save the shorter list, or change the theme and retry.")

    if state.get("saved_playlist_url"):
        st.success("Playlist created.")
        st.link_button("Open playlist in Spotify", state.saved_playlist_url)
    elif st.button(f"Save private playlist with {len(tracks)} songs to Spotify", type="primary"):
        try:
            state.saved_playlist_url = create_playlist(
                spotify,
                name or "Taste Studio playlist",
                f"Created with Taste Studio. Theme: {theme}",
                [t["uri"] for t in tracks],
            )
            st.rerun()
        except Exception as exc:
            if getattr(exc, "http_status", None) == 403:
                st.error(
                    "Spotify denied playlist creation. Sign out and connect again to grant access; "
                    "if it keeps failing, check that your account is allowed to use this app in "
                    "the Spotify Developer Dashboard."
                )
            else:
                st.error(f"Could not create the Spotify playlist: {exc}")
