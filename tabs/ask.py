from typing import Any

import streamlit as st

from ai_service import ask_music_assistant


def render(spotify: Any, data: dict[str, Any]) -> None:
    st.subheader("Ask about your listening")
    st.caption(
        f"Uses your top {len(data['top_tracks'])} tracks, top {len(data['top_artists'])} artists "
        f"and {len(data['recent_tracks'])} recent plays."
    )
    question = st.text_area(
        "Question",
        placeholder="What moods or genres seem to show up most in my listening?",
        key="music_question",
    )
    if st.button("Ask", key="ask_ai", disabled=not question.strip()):
        with st.spinner("Thinking..."):
            try:
                st.session_state.music_answer = ask_music_assistant(question.strip(), data)
            except Exception as exc:
                st.error(f"Could not get an answer from Groq: {exc}")
    if st.session_state.get("music_answer"):
        st.markdown(st.session_state.music_answer)
