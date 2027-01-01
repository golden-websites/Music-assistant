"""Validation for the Music Archive 1.0.0 JSON contract."""

from __future__ import annotations

import re
from collections.abc import Iterable
from urllib.parse import urlparse

COLLECTIONS = (
    "tracks",
    "artists",
    "languages",
    "genres",
    "moods",
    "sources",
    "trackSources",
    "playlists",
)
ID_PATTERN = re.compile(r"[a-z][a-z0-9_-]*")
URL_FIELDS = {
    "tracks": ("spotifyUrl",),
    "artists": ("spotifyUrl", "websiteUrl"),
    "sources": ("url",),
    "trackSources": ("referenceUrl",),
    "playlists": ("url",),
}


class ValidationError(ValueError):
    """Raised when an archive does not match the supported contract."""


def validate_archive(data: object) -> list[str]:
    """Return structural and relationship errors without mutating *data*."""
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["archive root must be an object"]
    if data.get("schemaVersion") != "1.0.0":
        errors.append("schemaVersion must be 1.0.0")
    ids: dict[str, set[str]] = {}
    for collection in COLLECTIONS:
        rows = data.get(collection)
        if not isinstance(rows, list):
            errors.append(f"{collection} must be an array")
            continue
        seen: set[str] = set()
        for index, row in enumerate(rows):
            if not isinstance(row, dict):
                errors.append(f"{collection}[{index}] must be an object")
                continue
            record_id = row.get("id")
            if collection == "trackSources":
                if not isinstance(record_id, str):
                    record_id = None
            elif not isinstance(record_id, str) or not ID_PATTERN.fullmatch(record_id):
                errors.append(f"{collection}[{index}] has an invalid id")
            elif record_id in seen:
                errors.append(f"{collection} contains duplicate id {record_id}")
            else:
                seen.add(record_id)
            if collection == "tracks" and not isinstance(row.get("title"), str):
                errors.append(f"{collection}[{index}] requires a title")
        ids[collection] = seen

    relations = (
        ("tracks", "artistIds", "artists"),
        ("tracks", "languageIds", "languages"),
        ("tracks", "genreIds", "genres"),
        ("tracks", "moodIds", "moods"),
        ("playlists", "trackIds", "tracks"),
    )
    for collection, field, target in relations:
        for row in data.get(collection, []) if isinstance(data.get(collection), list) else []:
            values = row.get(field, []) if isinstance(row, dict) else []
            if not isinstance(values, list):
                errors.append(f"{row.get('id', '?')}.{field} must be an array")
                continue
            if len(values) != len(set(values)):
                errors.append(f"{row.get('id', '?')} contains duplicate {field}")
            missing = set(values) - ids.get(target, set())
            if missing:
                errors.append(
                    f"{row.get('id', '?')} references missing {target}: "
                    f"{', '.join(sorted(map(str, missing)))}"
                )

    for row in data.get("trackSources", []) if isinstance(data.get("trackSources"), list) else []:
        if not isinstance(row, dict):
            continue
        track_id = row.get("trackId")
        source_id = row.get("sourceId")
        if track_id not in ids.get("tracks", set()):
            errors.append(f"trackSources references missing tracks: {track_id}")
        if source_id not in ids.get("sources", set()):
            errors.append(f"trackSources references missing sources: {source_id}")

    for collection, fields in URL_FIELDS.items():
        rows = data.get(collection, []) if isinstance(data.get(collection), list) else []
        for row in rows:
            if not isinstance(row, dict):
                continue
            for field in fields:
                value = row.get(field)
                if value is None:
                    continue
                if not isinstance(value, str):
                    errors.append(f"{collection}.{field} must be a string or null")
                    continue
                parsed = urlparse(value)
                if parsed.scheme not in ("http", "https") or not parsed.netloc:
                    errors.append(f"invalid URL in {collection}.{field}: {value}")

    seen_refs: set[tuple[object, object, object]] = set()
    for row in data.get("trackSources", []) if isinstance(data.get("trackSources"), list) else []:
        if not isinstance(row, dict):
            continue
        key = (row.get("trackId"), row.get("sourceId"), row.get("referenceUrl"))
        if key in seen_refs:
            errors.append(f"duplicate track-source relationship: {key}")
        seen_refs.add(key)
    return errors


def require_valid(data: object) -> None:
    """Raise ValidationError if the archive is invalid."""
    errors = validate_archive(data)
    if errors:
        raise ValidationError("; ".join(errors))
