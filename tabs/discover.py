from typing import Any

import streamlit as st

from song_matcher import find_related_songs
from spotify_service import search_tracks


def render(spotify: Any, data: dict[str, Any]) -> None:
    st.subheader("Find related songs")
    st.caption("Skips anything in your top tracks and recent plays. That sample is limited, so a result may still be familiar.")
    song_query = st.text_input(
        "Song",
        placeholder="Title and artist",
        key="discovery_song_query",
    )
    if st.button("Search Spotify", key="search_discovery_song", disabled=not song_query.strip()):
        st.session_state.pop("discovery_recommendations", None)
        st.session_state.pop("discovery_error", None)
        st.session_state.pop("discovery_search_error", None)
        st.session_state.discovery_search_query = song_query.strip()
        try:
            st.session_state.discovery_search_results = search_tracks(
                spotify,
                song_query.strip(),
                limit=10,
            )
        except Exception as exc:
            st.session_state.discovery_search_results = []
            st.session_state.discovery_search_error = str(exc)

    search_matches_current_query = (
        st.session_state.get("discovery_search_query") == song_query.strip()
    )
    if search_matches_current_query:
        search_error = st.session_state.get("discovery_search_error")
        if search_error:
            st.error(f"Could not search Spotify for that song: {search_error}")

    discovery_tracks = (
        st.session_state.get("discovery_search_results", [])
        if search_matches_current_query
        else []
    )
    selected_seed = None
    if discovery_tracks:
        tracks_by_id = {
            track["id"]: track
            for track in discovery_tracks
            if track.get("id")
        }
        if tracks_by_id:
            selected_seed_id = st.selectbox(
                "Choose the song",
                options=list(tracks_by_id),
                format_func=lambda track_id: (
                    f'{tracks_by_id[track_id]["name"]} · '
                    f'{", ".join(tracks_by_id[track_id]["artists"])}'
                ),
                key="discovery_seed_id",
            )
            selected_seed = tracks_by_id[selected_seed_id]
            discovery_count = st.number_input(
                "Number of recommendations",
                min_value=1,
                max_value=20,
                value=5,
                step=1,
                key="discovery_count",
            )
            if st.button("Recommend related songs", type="primary", key="recommend_related_songs"):
                st.session_state.pop("discovery_recommendations", None)
                st.session_state.discovery_recommended_seed_id = selected_seed_id
                st.session_state.discovery_recommendation_count = int(discovery_count)
                st.session_state.pop("discovery_error", None)
                try:
                    st.session_state.discovery_recommendations = find_related_songs(
                        spotify,
                        selected_seed,
                        data,
                        int(discovery_count),
                    )
                except Exception as exc:
                    st.session_state.discovery_error = str(exc)

            recommendations_are_current = (
                st.session_state.get("discovery_recommended_seed_id") == selected_seed_id
                and st.session_state.get("discovery_recommendation_count") == int(discovery_count)
            )
            if recommendations_are_current and st.session_state.get("discovery_error"):
                st.error(
                    "Could not generate song recommendations: "
                    f'{st.session_state.discovery_error}'
                )
            elif recommendations_are_current and "discovery_recommendations" in st.session_state:
                recommendations = st.session_state.discovery_recommendations
                if recommendations:
                    st.write(f"Related tracks not found in your sample ({len(recommendations)}):")
                    for index, track in enumerate(recommendations, start=1):
                        artist_names = ", ".join(track["artists"])
                        col_track, col_link = st.columns([4, 1])
                        col_track.write(f"{index}. {track['name']} · {artist_names}")
                        col_link.link_button(
                            "Open in Spotify",
                            f"https://open.spotify.com/track/{track['id']}"
                        )
                else:
                    st.info(
                        "No related tracks could be verified on Spotify. "
                        "Try another seed song."
                    )
    elif (
        search_matches_current_query
        and song_query.strip()
        and not st.session_state.get("discovery_search_error")
    ):
        st.info("Spotify returned no matching tracks. Try a different title or include the artist.")
