from typing import Any


def format_track(track: dict[str, Any]) -> str:
    artists = ", ".join(artist["name"] for artist in track["artists"])
    return f'{track["name"]} · {artists}'


def playlist_track_count(playlist: dict[str, Any]) -> int | None:
    for field in ("items", "tracks"):
        track_collection = playlist.get(field)
        if isinstance(track_collection, dict):
            total = track_collection.get("total")
            if isinstance(total, int):
                return total
    return None


def format_playlist_option(playlist: dict[str, Any]) -> str:
    name = playlist.get("name", "Untitled playlist")
    track_count = playlist_track_count(playlist)
    if track_count is None:
        return f"{name} (track count unavailable)"
    return f"{name} ({track_count} tracks)"
