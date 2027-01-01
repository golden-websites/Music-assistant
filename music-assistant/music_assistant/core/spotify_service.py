"""Spotify oEmbed artwork lookup using only the Python standard library."""

from __future__ import annotations

import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from collections.abc import Callable


class SpotifyArtworkError(RuntimeError):
    """Raised when Spotify artwork cannot be retrieved."""


def parse_oembed(payload: object) -> str | None:
    """Extract a thumbnail URL from an oEmbed response."""
    if not isinstance(payload, dict):
        return None
    thumbnail = payload.get("thumbnail_url")
    return thumbnail if isinstance(thumbnail, str) and thumbnail.strip() else None


def fetch_spotify_artwork(url: str, timeout: float = 12.0) -> str:
    """Fetch and return Spotify oEmbed thumbnail_url for *url*."""
    endpoint = "https://open.spotify.com/oembed?" + urlencode({"url": url})
    request = Request(endpoint, headers={"Accept": "application/json", "User-Agent": "Music-Assistant/1"})
    try:
        with urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                raise SpotifyArtworkError(f"HTTP {response.status}")
            payload = json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError) as exc:
        raise SpotifyArtworkError(str(exc)) from exc
    thumbnail = parse_oembed(payload)
    if not thumbnail:
        raise SpotifyArtworkError("Spotify did not provide thumbnail artwork")
    return thumbnail


def fill_missing_covers(
    tracks: list[dict],
    fetcher: Callable[[str], str] = fetch_spotify_artwork,
) -> tuple[int, list[str]]:
    """Fill missing covers only and return (success_count, failures)."""
    success = 0
    failures = []
    for track in tracks:
        if track.get("cover") or not track.get("spotifyUrl"):
            continue
        try:
            track["cover"] = fetcher(str(track["spotifyUrl"]))
            success += 1
        except (SpotifyArtworkError, OSError, ValueError) as exc:
            failures.append(f"{track.get('title', track.get('id'))}: {exc}")
    return success, failures
