from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from music_assistant.core.archive_manager import ArchiveManager
from music_assistant.core.content_service import names_for_ids, next_id
from music_assistant.core.schema_validator import ValidationError, require_valid


def archive() -> dict:
    return {
        "schemaVersion": "1.0.0",
        "archiveName": "Test",
        "tracks": [],
        "artists": [],
        "languages": [],
        "genres": [],
        "moods": [],
        "sources": [],
        "trackSources": [],
        "playlists": [],
    }


class ArchiveManagerTests(unittest.TestCase):
    def test_automatic_ids_are_unique_and_readable_relationship_names_map(self) -> None:
        existing = [{"id": "artist_1"}]
        first = next_id("artist", existing, "The Artist")
        second = next_id("artist", existing + [{"id": first}], "The Artist")
        self.assertRegex(first, r"^artist_[0-9a-f]{16}$")
        self.assertNotEqual(first, second)
        self.assertEqual(names_for_ids(["artist_1"], [{"id": "artist_1", "name": "The Artist"}]),
                         ["The Artist"])

    def test_playlist_track_order_persists_on_reload(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "archive.json"
            data = archive()
            data["tracks"] = [
                {"id": "track_1", "title": "One", "artistIds": [], "languageIds": [],
                 "genreIds": [], "moodIds": [], "cover": None, "spotifyUrl": None},
                {"id": "track_2", "title": "Two", "artistIds": [], "languageIds": [],
                 "genreIds": [], "moodIds": [], "cover": None, "spotifyUrl": None},
            ]
            data["playlists"] = [{
                "id": "playlist_1", "name": "Ordered", "platform": "spotify",
                "owner": "Me", "url": None, "trackIds": ["track_2", "track_1"],
            }]
            path.write_text(json.dumps(data), encoding="utf-8")
            manager = ArchiveManager(path)
            manager.load()
            manager.save()
            reloaded = ArchiveManager(path).load()
            self.assertEqual(reloaded["playlists"][0]["trackIds"], ["track_2", "track_1"])

    def test_load_save_persian_and_unknown_fields(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "archive.json"
            data = archive()
            data["tracks"] = [{
                "id": "track_1",
                "title": "آهنگ",
                "artistIds": [],
                "languageIds": [],
                "genreIds": [],
                "moodIds": [],
                "cover": None,
                "spotifyUrl": None,
                "futureField": {"kept": "سلام"},
            }]
            path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            manager = ArchiveManager(path)
            loaded = manager.load()
            loaded["tracks"][0]["title"] = "عنوان جدید"
            manager.mark_dirty()
            manager.save()
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(saved["tracks"][0]["title"], "عنوان جدید")
            self.assertEqual(saved["tracks"][0]["futureField"]["kept"], "سلام")
            self.assertTrue(list(path.parent.glob(".backups/*")) or list((path.parent / ".backups").glob("*")))

    def test_invalid_archive_is_rejected_before_save(self) -> None:
        data = archive()
        data["schemaVersion"] = "999"
        with self.assertRaises(ValidationError):
            require_valid(data)

    def test_atomic_save_replaces_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "archive.json"
            path.write_text(json.dumps(archive()), encoding="utf-8")
            manager = ArchiveManager(path)
            manager.load()
            manager.data["archiveName"] = "Updated"
            manager.save()
            self.assertEqual(json.loads(path.read_text())["archiveName"], "Updated")
            self.assertFalse(list(Path(directory).glob(".archive.json.*.tmp")))


if __name__ == "__main__":
    unittest.main()
