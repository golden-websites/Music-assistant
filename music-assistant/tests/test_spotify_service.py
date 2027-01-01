from __future__ import annotations

import io
import json
import unittest
from unittest.mock import patch

from music_assistant.core.spotify_service import (
    SpotifyArtworkError, fetch_spotify_artwork, fill_missing_covers, parse_oembed,
)


class Response(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.close()


class SpotifyServiceTests(unittest.TestCase):
    def test_bulk_fill_never_overwrites_existing_cover(self) -> None:
        tracks = [
            {"id": "1", "title": "Manual", "spotifyUrl": "x", "cover": "manual"},
            {"id": "2", "title": "Missing", "spotifyUrl": "x", "cover": None},
        ]
        success, failures = fill_missing_covers(tracks, lambda _url: "spotify-cover")
        self.assertEqual(success, 1)
        self.assertEqual(failures, [])
        self.assertEqual(tracks[0]["cover"], "manual")
        self.assertEqual(tracks[1]["cover"], "spotify-cover")

    def test_parses_thumbnail_url(self) -> None:
        self.assertEqual(
            parse_oembed({"thumbnail_url": "https://i.scdn.co/image/abc"}),
            "https://i.scdn.co/image/abc",
        )

    def test_missing_thumbnail_is_rejected(self) -> None:
        self.assertIsNone(parse_oembed({"title": "Track"}))

    @patch("music_assistant.core.spotify_service.urlopen")
    def test_fetches_oembed_thumbnail(self, urlopen) -> None:
        urlopen.return_value = Response(json.dumps({"thumbnail_url": "https://i.scdn.co/image/abc"}).encode())
        self.assertEqual(fetch_spotify_artwork("https://open.spotify.com/track/1"),
                         "https://i.scdn.co/image/abc")

    @patch("music_assistant.core.spotify_service.urlopen")
    def test_http_and_timeout_errors_are_wrapped(self, urlopen) -> None:
        urlopen.side_effect = TimeoutError("timed out")
        with self.assertRaises(SpotifyArtworkError):
            fetch_spotify_artwork("https://open.spotify.com/track/1")


if __name__ == "__main__":
    unittest.main()
