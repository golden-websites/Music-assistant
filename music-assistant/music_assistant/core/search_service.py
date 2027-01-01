"""Responsive, dependency-free search helpers."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any


def normalize(value: object) -> str:
    return str(value or "").casefold()


def track_search(
    tracks: Iterable[dict],
    artists: Iterable[dict],
    categories: dict[str, Iterable[dict]],
    query: str = "",
    missing: str = "",
) -> list[dict]:
    artist_names = {row.get("id"): row.get("name", "") for row in artists}
    category_names = {
        kind: {row.get("id"): row.get("name", "") for row in rows}
        for kind, rows in categories.items()
    }
    needle = normalize(query)
    result = []
    for track in tracks:
        haystack = " ".join(
            [
                str(track.get("title", "")),
                " ".join(artist_names.get(i, "") for i in track.get("artistIds", [])),
                " ".join(
                    category_names["genres"].get(i, "")
                    for i in track.get("genreIds", [])
                ),
                " ".join(
                    category_names["moods"].get(i, "")
                    for i in track.get("moodIds", [])
                ),
                " ".join(
                    category_names["languages"].get(i, "")
                    for i in track.get("languageIds", [])
                ),
            ]
        )
        if needle and needle not in normalize(haystack):
            continue
        if missing == "Spotify" and track.get("spotifyUrl"):
            continue
        if missing == "Sources" and track.get("_source_count", 0):
            continue
        if missing == "Genres" and track.get("genreIds"):
            continue
        if missing == "Moods" and track.get("moodIds"):
            continue
        if missing == "Languages" and track.get("languageIds"):
            continue
        result.append(track)
    return result
