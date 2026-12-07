"""Print a Spotify refresh token for the demo account, for SPOTIFY_REFRESH_TOKEN.

Run from the project folder with the .env set up:  python scripts/get_refresh_token.py

1. Log out of Spotify in your browser first (or use a private window), then open the printed URL.
2. Sign in as the DEMO account and approve.
3. The browser goes to http://127.0.0.1:8501/?code=... (it may show "can't connect"; that's fine).
   Copy that whole address and paste it here.

Your normal .cache sign-in is not touched.
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from spotipy.cache_handler import MemoryCacheHandler  # noqa: E402
from spotipy.oauth2 import SpotifyOAuth  # noqa: E402

import spotify_service  # noqa: E402 (loads .env)


def main() -> None:
    oauth = SpotifyOAuth(
        client_id=os.environ["SPOTIFY_CLIENT_ID"],
        client_secret=os.environ["SPOTIFY_CLIENT_SECRET"],
        redirect_uri=os.getenv("SPOTIFY_REDIRECT_URI", "http://127.0.0.1:8501"),
        scope=spotify_service.SCOPES,
        open_browser=False,
        show_dialog=True,
        cache_handler=MemoryCacheHandler(),
    )
    print("Open this URL, sign in as the demo account, and approve:\n")
    print(oauth.get_authorize_url())
    redirected = input("\nPaste the full address you were redirected to: ").strip()
    code = oauth.parse_response_code(redirected)
    token = oauth.get_access_token(code, as_dict=True, check_cache=False)
    print("\nSPOTIFY_REFRESH_TOKEN =", token["refresh_token"])
    print("\nKeep this secret: anyone with it can act as the demo account.")


if __name__ == "__main__":
    main()
