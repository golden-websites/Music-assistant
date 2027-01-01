"""Relationship-aware content operations and quality checks."""

from __future__ import annotations

from collections import Counter
from urllib.parse import urlparse

from .schema_validator import validate_archive


def next_id(prefix: str, existing: list[dict]) -> str:
    import hashlib

    base = 1
    ids = {str(row.get("id")) for row in existing}
    while f"{prefix}_{base:06d}" in ids:
        base += 1
    return f"{prefix}_{base:06d}"


def quality_issues(data: dict) -> list[dict]:
    """Return errors, warnings, and suggestions for a loaded archive."""
    issues = []
    for message in validate_archive(data):
        issues.append({"level": "Error", "record": "-", "message": message})

    tracks = data.get("tracks", [])
    artists = data.get("artists", [])
    track_sources = data.get("trackSources", [])
    source_track_ids = {row.get("trackId") for row in track_sources}
    for track in tracks:
        track_id = track.get("id", "?")
        missing = []
        if not track.get("artistIds"):
            missing.append("artists")
        if not track.get("spotifyUrl"):
            missing.append("Spotify link")
        if track_id not in source_track_ids:
            missing.append("exact source reference")
        if not track.get("genreIds"):
            missing.append("genre")
        if not track.get("moodIds"):
            missing.append("mood")
        if missing:
            issues.append(
                {
                    "level": "Warning",
                    "record": track_id,
                    "message": f"Incomplete metadata: missing {', '.join(missing)}",
                }
            )
        for field in ("spotifyUrl", "cover"):
            value = track.get(field)
            if value and not valid_url(value):
                issues.append(
                    {"level": "Error", "record": track_id, "message": f"Invalid {field}: {value}"}
                )

    def duplicates(rows: list[dict], field: str) -> None:
        counts = Counter(str(row.get(field, "")).strip().casefold() for row in rows)
        for value, count in counts.items():
            if value and count > 1:
                issues.append(
                    {
                        "level": "Warning",
                        "record": value,
                        "message": f"Duplicate {field} value appears {count} times",
                    }
                )

    duplicates(tracks, "title")
    duplicates(artists, "name")
    return issues


def valid_url(value: object) -> bool:
    if not isinstance(value, str):
        return False
    parsed = urlparse(value)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)
