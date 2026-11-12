# Spotify Taste Studio

A local Streamlit app for exploring Spotify listening data, discovering songs related to a seed track, asking a Groq model about your music taste, creating private playlists from AI-generated song suggestions, and analyzing playlists.

## Requirements

- Python 3.10 or newer
- A Spotify developer app
- An Anthropic API key

## Setup

1. Create an app in the [Spotify Developer Dashboard](https://developer.spotify.com/dashboard).
2. Add `http://127.0.0.1:8501` as a **Redirect URI** in the Spotify app settings.
3. Copy `.env.example` to `.env` and set `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`, and `GROQ_API_KEY`. `GROQ_MODEL` is optional (default `llama-3.3-70b-versatile`).
4. Create and activate a virtual environment, then install dependencies:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

5. Start the app:

   ```powershell
   streamlit run app.py
   ```

Open the local URL shown by Streamlit and connect Spotify. The first load fetches your top tracks and artists (Spotify's medium-term range) and up to 50 recently played tracks. Select **Load / refresh my listening data** again to refresh the sample.

The **Playlist analysis** tab can load your Spotify playlists, show a genre-share pie chart, and answer questions using the selected playlist's accessible tracks. Genre percentages use Spotify's artist-level genre tags; a track's share is split evenly among its unique artist genres, and tracks without tags are counted as **Unknown**. Spotify may not provide genre tags for every artist. If you have already connected before using this feature, sign out and connect again so Spotify can grant the new `playlist-read-private` and `playlist-read-collaborative` permissions.

The **Discover songs** tab searches Spotify for a seed track, then asks Groq for related songs and verifies each on Spotify. Recommendations are filtered against the loaded top-track and recent-play samples, but those samples are limited and cannot guarantee a song is truly unheard.

## Notes

- Keep `.env` private; it contains API credentials and is ignored by Git.
- Spotify data stays in the active Streamlit session. When you ask a question or generate a playlist, music profile data is sent to Groq for inference. Playlist questions send the selected playlist's accessible track metadata and genre statistics.
- For playlists, Groq proposes songs (title and artist), and each one is looked up on Spotify and kept only if the title and artist match a real track. The app runs up to three rounds to fill the requested count and lets you save a shorter playlist if it falls short.
- Song discovery sends the selected track and top-artist context to Groq, which proposes related songs that are then verified on Spotify. Tracks found in the loaded top tracks, recent plays, or the seed are excluded.
- Playlists are saved privately only after you choose the save button.
- Spotify and Groq API/model availability may depend on the account and region. The app displays API errors instead of silently substituting results.
- This starter uses Spotify's standard authorization-code flow and local Streamlit session state; it is intended for local development, not multi-user production hosting.
