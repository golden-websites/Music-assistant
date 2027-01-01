"""Central label catalog for current and future localization."""

from __future__ import annotations

LABELS = {
    "app_title": "Music Assistant",
    "dashboard": "Dashboard",
    "tracks": "Tracks",
    "artists": "Artists",
    "playlists": "Playlists",
    "sources": "Sources",
    "categories": "Categories",
    "quality": "Content Quality",
    "settings": "Settings",
    "save": "Save",
    "search": "Search",
    "add": "Add",
    "edit": "Edit",
    "delete": "Delete",
    "refresh": "Refresh",
    "connected": "Connected archive",
    "select_directory": "Select Music Website Directory",
}


def t(key: str) -> str:
    return LABELS.get(key, key)
