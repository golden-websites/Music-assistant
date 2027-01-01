from __future__ import annotations

import unittest

from music_assistant.core.content_service import quality_issues
from music_assistant.core.schema_validator import validate_archive


class RelationshipTests(unittest.TestCase):
    def base(self) -> dict:
        return {
            "schemaVersion": "1.0.0",
            "archiveName": "Test",
            "tracks": [{
                "id": "track_1", "title": "Title", "artistIds": ["artist_1"],
                "languageIds": [], "genreIds": [], "moodIds": [],
                "cover": None, "spotifyUrl": None,
            }],
            "artists": [{"id": "artist_1", "name": "Artist", "spotifyUrl": None, "websiteUrl": None}],
            "languages": [], "genres": [], "moods": [],
            "sources": [{"id": "source_1", "name": "Source", "type": "telegram", "owner": None,
                         "url": "https://t.me/example"}],
            "trackSources": [{"trackId": "track_1", "sourceId": "source_1",
                              "referenceUrl": "https://t.me/example/1"}],
            "playlists": [{"id": "playlist_1", "name": "Playlist", "platform": "spotify",
                           "owner": "Me", "url": "https://open.spotify.com/playlist/1",
                           "trackIds": ["track_1"]}],
        }

    def test_relationships_validate(self) -> None:
        self.assertEqual(validate_archive(self.base()), [])

    def test_broken_relationship_is_reported(self) -> None:
        data = self.base()
        data["tracks"][0]["artistIds"] = ["missing"]
        self.assertTrue(any("missing" in error for error in validate_archive(data)))

    def test_quality_identifies_missing_editorial_metadata(self) -> None:
        issues = quality_issues(self.base())
        self.assertTrue(any(issue["level"] == "Warning" and "genre" in issue["message"] for issue in issues))

    def test_duplicate_track_source_relationship_is_reported(self) -> None:
        data = self.base()
        data["trackSources"].append(dict(data["trackSources"][0]))
        self.assertTrue(any("duplicate track-source" in error for error in validate_archive(data)))


if __name__ == "__main__":
    unittest.main()
