# Taste Studio

A local Streamlit app that reads your Spotify listening data and uses a Groq-hosted model to answer questions about it, build playlists, find related songs, and analyze your playlists.

It is a single-user app meant to run on your own machine. It is not set up for multi-user hosting.

## What it does

| Tab | What you get |
|---|---|
| **Habits** | Your top artists and tracks, genre and decade breakdowns, and the hours you listen. |
| **Ask** | Free-form questions about your top 50 tracks, top 20 artists and last 50 plays. |
| **Build** | A playlist from a theme such as "punk from California in the late 70s". You can save it to Spotify as a private playlist. |
| **Discover** | Songs related to a track you pick, skipping anything already in your top tracks and recent plays. |
| **Playlists** | An overview of one of your playlists, plus a chat that can filter it, for example "songs sung by women in a language other than English". |

## Requirements

- Python 3.10 or newer
- A Spotify developer app (free)
- A Groq API key (free tier works)

## Setup

1. Create an app in the [Spotify Developer Dashboard](https://developer.spotify.com/dashboard).
2. In the app's settings, add `http://127.0.0.1:8501` as a **Redirect URI**.
3. Create a file named `.env` in the project folder:

   ```
   SPOTIFY_CLIENT_ID=your-client-id
   SPOTIFY_CLIENT_SECRET=your-client-secret
   SPOTIFY_REDIRECT_URI=http://127.0.0.1:8501

   GROQ_API_KEY=your-groq-key
   GROQ_MODEL=openai/gpt-oss-120b
   ```

   `GROQ_MODEL` is optional and defaults to `llama-3.3-70b-versatile`. Larger models know more songs and make fewer mistakes.

4. Create a virtual environment and install the dependencies:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

5. Start the app:

   ```powershell
   streamlit run app.py
   ```

Open the URL Streamlit prints, then choose **Continue with Spotify**. Your listening data loads automatically after sign-in. The sign-in is remembered between runs until you choose **Sign out**. Reload the page to fetch fresh data.

## How playlist generation works

The Build and Discover tabs use the same three steps, in up to three rounds:

1. **Propose.** The model suggests real songs as title, artist and year.
2. **Verify.** Each suggestion is searched on Spotify and kept only if the title and artist match a real track. Invented songs are dropped here. When several versions exist, the one closest to the stated year is used.
3. **Review.** The model checks the verified tracks against your request and removes any that break it, such as the wrong era or a title that only contains a relevant word.

The result prefers at most two tracks per artist. That limit is relaxed if the playlist would otherwise come up short, or if the request is about one artist.

A playlist can come back shorter than you asked for. That means fewer real songs fit the request, and you can still save the shorter list.

## How playlist analysis works

Playlists can be large, so the model never reads the whole track list.

1. Each unique artist is tagged once by the model with gender, languages, country and genres. Tags are saved in `.artist_tags.json`, so later runs only tag new artists. If tagging is interrupted, running the analysis again resumes where it stopped.
2. The overview is written from statistics computed over every track.
3. For a chat question, the model writes a small filter and the app applies it to every track. The matching list is exact for the tags it has. Questions that are not about those attributes are answered from the statistics.

## Limits to know about

- **Spotify rate limits.** Building a playlist makes a few dozen searches. Many playlists in a short time can get the app blocked from searching for up to a day. The app reports this instead of hanging.
- **Spotify no longer returns genres or popularity.** Genres shown in the app come from the model's tags.
- **Tags come from the model's knowledge.** They can be wrong, and they describe the artist, not each song. Obscure artists are often tagged "unknown" and are left out of filters.
- **Playlist quality depends on the model.** Small models suggest more songs that do not exist, so more are dropped and playlists come back shorter.
- **Some playlists cannot be read.** Spotify blocks access to certain playlists you do not own.
- **Listening data is a sample.** Top lists cover roughly six months and recent plays cover the last 50 tracks.

## Privacy

- `.env` holds your API credentials, `.cache` holds your Spotify sign-in token, and `.artist_tags.json` holds the artist tags. All three are ignored by Git. Do not share them.
- Your listening data stays on your machine, except for what is sent to Groq to answer a request: track and artist names, your top artists, and playlist statistics.
- Nothing is written to your Spotify account unless you choose to save a playlist. Saved playlists are private.

## Project layout

| Path | Purpose |
|---|---|
| `app.py` | Sign-in, data loading and the tab layout. |
| `tabs/` | One module per tab, each with a `render(spotify, data)` function. |
| `spotify_service.py` | All Spotify calls: sign-in, listening data, playlists, search, saving. |
| `ai_service.py` | All Groq calls: the chat helper, song proposals and the review step. |
| `song_matcher.py` | The propose, verify and review pipeline. |
| `playlist_chat.py` | Artist tagging, playlist statistics and the chat filter. |
| `oauth_state.py` | Checks that a sign-in redirect really came from this app. |
| `ui.py`, `.streamlit/config.toml` | Styling and the black and green theme. |
| `tests/` | Offline tests for the parsing, matching and filter logic. |

## Tests

```powershell
python -m unittest
```

The tests replace Spotify and Groq with fakes, so they need no credentials and make no network calls.
