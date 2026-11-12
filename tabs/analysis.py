from typing import Any

import streamlit as st

from playlist_chat import answer_question, describe_playlist, stats_summary, tag_artists
from spotify_service import get_playlist_tracks, get_user_playlists
from tabs.common import format_playlist_option

_ACCESS_DENIED = (
    "Spotify denied access. Sign out and connect again to grant playlist access. Spotify also "
    "blocks reading some playlists you don't own."
)


def render(spotify: Any, data: dict[str, Any]) -> None:
    st.subheader("Playlist analysis")
    st.caption("Artists are tagged once from the model's knowledge (gender, language, country, genre) and cached. Tags are per artist and can be wrong.")
    if st.button("Load my playlists", key="load_playlists"):
        st.session_state.pop("user_playlists", None)
        st.session_state.pop("playlist_analysis", None)
        try:
            st.session_state.user_playlists = get_user_playlists(spotify)
        except Exception as exc:
            if getattr(exc, "http_status", None) == 403:
                st.error(_ACCESS_DENIED)
            else:
                st.error(f"Could not load your Spotify playlists: {exc}")

    playlists = st.session_state.get("user_playlists", [])
    selected_playlist_id = None
    if playlists:
        playlists_by_id = {playlist["id"]: playlist for playlist in playlists if playlist.get("id")}
        if playlists_by_id:
            selected_playlist_id = st.selectbox(
                "Choose a playlist",
                options=list(playlists_by_id),
                format_func=lambda selected_id: format_playlist_option(
                    playlists_by_id[selected_id]
                ),
                key="analysis_playlist_id",
            )
            if st.button("Analyze selected playlist", key="analyze_playlist"):
                st.session_state.pop("playlist_analysis", None)
                try:
                    playlist = playlists_by_id[selected_playlist_id]
                    with st.spinner("Loading tracks..."):
                        playlist_tracks = get_playlist_tracks(spotify, selected_playlist_id)
                    names = sorted({a for track in playlist_tracks for a in track["artists"]})
                    progress = st.progress(0.0, text=f"Tagging {len(names)} artists with AI (saved as it goes)...")
                    tags = tag_artists(
                        names,
                        on_progress=lambda done, total: progress.progress(
                            done / max(total, 1), text=f"Tagged {done} of {total} new artists"
                        ),
                    )
                    progress.empty()
                    summary = stats_summary(playlist_tracks, tags)
                    with st.spinner("Summarizing..."):
                        overview = describe_playlist(playlist.get("name", "Playlist"), summary)
                    st.session_state.playlist_analysis = {
                        "playlist": playlist,
                        "tracks": playlist_tracks,
                        "tags": tags,
                        "summary": summary,
                        "overview": overview,
                        "chat": [],
                        "playlist_id": selected_playlist_id,
                    }
                except Exception as exc:
                    if getattr(exc, "http_status", None) == 403:
                        st.error(_ACCESS_DENIED)
                    else:
                        st.error(
                            f"Could not analyze the selected playlist: {exc}. "
                            "Click Analyze again to resume; tagging progress is saved."
                        )
    elif "user_playlists" in st.session_state:
        st.info("No Spotify playlists were returned for this account.")

    analysis = st.session_state.get("playlist_analysis")
    if analysis and analysis["playlist_id"] == selected_playlist_id:
        st.markdown(f"### {analysis['playlist'].get('name', 'Playlist')}")
        st.metric("Tracks analyzed", len(analysis["tracks"]))
        st.markdown(analysis["overview"])

        st.subheader("Ask about this playlist")
        for message in analysis["chat"]:
            with st.chat_message(message["role"]):
                st.markdown(message["text"])
                if message.get("tracks"):
                    st.dataframe(message["tracks"], width="stretch", hide_index=True)
        question = st.chat_input("e.g. Which songs are sung by women in a language other than English?")
        if question:
            analysis["chat"].append({"role": "user", "text": question})
            try:
                with st.spinner("Searching..."):
                    text, matched = answer_question(
                        question, analysis["tracks"], analysis["tags"], analysis["summary"]
                    )
                rows = [
                    {
                        "Title": t["name"],
                        "Artists": ", ".join(t["artists"]),
                        "Year": (t.get("release_date") or "")[:4],
                    }
                    for t in matched
                ]
                analysis["chat"].append({"role": "assistant", "text": text, "tracks": rows})
            except Exception as exc:
                analysis["chat"].append({"role": "assistant", "text": f"Sorry, that failed: {exc}"})
            st.rerun()
