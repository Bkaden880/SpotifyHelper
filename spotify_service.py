import os
from typing import Any

import requests
import spotipy
from dotenv import load_dotenv
from requests.adapters import HTTPAdapter
from spotipy.exceptions import SpotifyException
from spotipy.cache_handler import MemoryCacheHandler
from spotipy.oauth2 import SpotifyOAuth, SpotifyOauthError
from urllib3.util.retry import Retry

load_dotenv()

SCOPES = (
    "user-read-private user-top-read user-read-recently-played "
    "playlist-read-private playlist-read-collaborative playlist-modify-private"
)


def demo_refresh_token() -> str | None:
    """Set SPOTIFY_REFRESH_TOKEN (e.g. in hosting secrets) to run as a shared demo account.

    Visitors then skip Spotify sign-in and all see the demo account's data.
    """
    return os.getenv("SPOTIFY_REFRESH_TOKEN", "").strip() or None


def is_demo_mode() -> bool:
    return demo_refresh_token() is not None


def get_spotify_oauth() -> SpotifyOAuth:
    client_id = os.getenv("SPOTIFY_CLIENT_ID")
    client_secret = os.getenv("SPOTIFY_CLIENT_SECRET")
    redirect_uri = os.getenv("SPOTIFY_REDIRECT_URI", "http://127.0.0.1:8501")
    if not client_id or not client_secret:
        raise ValueError("Set SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET in your .env file.")
    refresh_token = demo_refresh_token()
    cache_handler = None
    if refresh_token:
        # expires_at=0 makes spotipy refresh on first use; nothing is written to disk.
        cache_handler = MemoryCacheHandler(
            {"access_token": "", "refresh_token": refresh_token, "expires_at": 0, "scope": SCOPES}
        )
    return SpotifyOAuth(
        client_id=client_id,
        client_secret=client_secret,
        redirect_uri=redirect_uri,
        scope=SCOPES,
        open_browser=False,
        cache_handler=cache_handler,
    )


def sign_in_with_code(code: str) -> None:
    """Exchange the code from Spotify's redirect for a token, saved in spotipy's cache file."""
    get_spotify_oauth().get_access_token(code, as_dict=False, check_cache=False)


def get_client() -> spotipy.Spotify | None:
    """Client for the saved sign-in, or None when signed out.

    spotipy owns the token from here: it refreshes it when needed, including mid-way
    through a long run, and writes the new one back to the cache file.
    """
    oauth = get_spotify_oauth()
    try:
        if not oauth.validate_token(oauth.cache_handler.get_cached_token()):
            return None
    except SpotifyOauthError:  # the saved token was revoked or can no longer be refreshed
        return None
    return spotipy.Spotify(auth_manager=oauth, requests_timeout=15, requests_session=_session())


def _session() -> requests.Session:
    """Retry brief server errors, but never sleep on a rate limit.

    By default the HTTP layer waits out Spotify's Retry-After header, which can be many hours,
    so a rate-limited app would appear to hang. Here a 429 is returned at once instead.
    """
    retry = Retry(
        total=3,
        backoff_factor=0.3,
        status_forcelist=(500, 502, 503, 504),
        respect_retry_after_header=False,
    )
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def sign_out() -> None:
    if is_demo_mode():
        return
    try:
        os.remove(get_spotify_oauth().cache_handler.cache_path)
    except (OSError, ValueError):
        pass


def _all_items(sp: spotipy.Spotify, page: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Collect the items from a paged Spotify response, following every `next` link."""
    items: list[dict[str, Any]] = []
    while page:
        items.extend(page.get("items", []))
        page = sp.next(page) if page.get("next") else None
    return items


def get_listening_data(sp: spotipy.Spotify) -> dict[str, Any]:
    return {
        "profile": sp.current_user(),
        "top_tracks": sp.current_user_top_tracks(limit=50, time_range="medium_term")["items"],
        "top_artists": sp.current_user_top_artists(limit=20, time_range="medium_term")["items"],
        "recent_tracks": sp.current_user_recently_played(limit=50)["items"],
    }


def get_user_playlists(sp: spotipy.Spotify) -> list[dict[str, Any]]:
    return _all_items(sp, sp.current_user_playlists(limit=50))


def get_playlist_tracks(sp: spotipy.Spotify, playlist_id: str) -> list[dict[str, Any]]:
    """Every music track in a playlist (episodes and removed items are skipped)."""
    tracks: list[dict[str, Any]] = []
    for item in _all_items(sp, sp.playlist_items(playlist_id, limit=100)):
        track = item.get("item") or item.get("track")
        if not track or track.get("type") != "track":
            continue
        album = track.get("album") or {}
        tracks.append(
            {
                "id": track.get("id"),
                "name": track.get("name", "Unknown track"),
                "artists": [artist.get("name", "Unknown artist") for artist in track.get("artists", [])],
                "album": album.get("name", ""),
                "release_date": album.get("release_date", ""),
            }
        )
    return tracks


class SpotifyRateLimited(RuntimeError):
    """Spotify returned 429 for search. The message says roughly how long to wait."""


def _wait_text(seconds: Any) -> str:
    try:
        seconds = int(seconds)
    except (TypeError, ValueError):
        return "a while"
    if seconds < 90:
        return f"about {seconds} seconds"
    if seconds < 90 * 60:
        return f"about {round(seconds / 60)} minutes"
    return f"about {round(seconds / 3600)} hours"


def search_tracks(sp: spotipy.Spotify, query: str, limit: int = 10) -> list[dict[str, Any]]:
    try:
        results = sp.search(q=query, type="track", limit=limit)
    except SpotifyException as exc:
        if exc.http_status == 429:
            wait = _wait_text((exc.headers or {}).get("Retry-After"))
            raise SpotifyRateLimited(
                f"Spotify is rate-limiting this app's searches. Try again in {wait}."
            ) from exc
        raise
    candidates: list[dict[str, Any]] = []
    for track in results.get("tracks", {}).get("items", []):
        album = track.get("album") or {}
        candidates.append(
            {
                "id": track.get("id"),
                "uri": track.get("uri"),
                "name": track.get("name", ""),
                "artists": [artist.get("name", "") for artist in track.get("artists", [])],
                "album": album.get("name", ""),
                "release_date": album.get("release_date", ""),
                "duration_ms": track.get("duration_ms"),
            }
        )
    return candidates


def create_playlist(sp: spotipy.Spotify, name: str, description: str, track_uris: list[str]) -> str:
    playlist = sp.current_user_playlist_create(name=name, public=False, description=description)
    if track_uris:
        sp.playlist_add_items(playlist["id"], track_uris)
    return playlist["external_urls"]["spotify"]
