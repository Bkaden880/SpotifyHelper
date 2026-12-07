from typing import Any

import streamlit as st

from oauth_state import consume_oauth_state, create_oauth_state
from playlist_chat import artist_genres
from spotify_service import (
    get_client,
    get_listening_data,
    get_spotify_oauth,
    is_demo_mode,
    sign_in_with_code,
    sign_out,
)
from tabs import analysis, ask, builder, discover, habits
from ui import apply_style

st.set_page_config(page_title="Taste Studio", layout="centered")
apply_style()
st.title("Taste Studio")


def handle_sign_in_redirect() -> None:
    """Finish sign-in when Spotify redirects back with ?code=...&state=..."""
    code = st.query_params.get("code")
    if not code:
        return
    state = st.query_params.get("state")
    st.query_params.clear()
    if not consume_oauth_state(state):
        st.error("Spotify sign-in could not be verified. Please start sign-in again.")
        return
    try:
        sign_in_with_code(code)
    except Exception as exc:
        st.error(f"Spotify sign-in failed: {exc}")
        return
    st.rerun()


def load_data(spotify: Any) -> dict[str, Any]:
    data = get_listening_data(spotify)
    try:  # Spotify no longer returns genres, so the top artists are tagged by the AI (cached).
        data["artist_genres"] = artist_genres([artist["name"] for artist in data["top_artists"]])
    except Exception as exc:
        data["artist_genres"] = {}
        data["artist_genres_error"] = str(exc)
    return data


def sign_out_button(label: str = "Sign out") -> None:
    if is_demo_mode():
        return
    if st.button(label):
        sign_out()
        st.session_state.clear()
        st.rerun()


handle_sign_in_redirect()

try:
    spotify = get_client()
    if spotify is None and is_demo_mode():
        st.error("The demo account's Spotify access has expired. Please let the app owner know.")
        st.stop()
    if spotify is None:
        st.subheader("Sign in")
        st.link_button(
            "Continue with Spotify",
            get_spotify_oauth().get_authorize_url(state=create_oauth_state()),
            type="primary",
        )
        st.stop()
except ValueError as exc:  # missing Spotify credentials in .env
    st.warning(str(exc))
    st.stop()

if "listening_data" not in st.session_state:
    try:
        with st.spinner("Loading your listening data..."):
            st.session_state.listening_data = load_data(spotify)
    except Exception as exc:
        st.error(f"Could not load listening data: {exc}")
        if st.button("Try again"):
            st.rerun()
        sign_out_button("Sign out and reconnect")
        st.stop()

data = st.session_state.listening_data

with st.sidebar:
    st.write(data["profile"].get("display_name", "Spotify listener"))
    st.caption("Top lists cover about 6 months. Recent plays: last 50.")
    if is_demo_mode():
        st.info(
            "Demo mode: you are using a shared demo Spotify account, so no sign-in is needed. "
            "Try Build with a theme like *upbeat 80s synth-pop under 4 minutes*."
        )
    sign_out_button()

TABS = [
    ("Habits", habits),
    ("Ask", ask),
    ("Build", builder),
    ("Discover", discover),
    ("Playlists", analysis),
]
for tab, (_, module) in zip(st.tabs([title for title, _ in TABS]), TABS):
    with tab:
        module.render(spotify, data)
