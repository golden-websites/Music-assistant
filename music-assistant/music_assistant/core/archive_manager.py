"""Safe loading, editing, and saving of a Music Archive document."""

from __future__ import annotations

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from .backup_manager import create_backup
from .schema_validator import COLLECTIONS, require_valid


class ArchiveManager:
    """Own an archive document and provide safe persistence operations."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path else None
        self.data: dict = {}
        self.dirty = False

    def load(self, path: Path | None = None) -> dict:
        path = Path(path) if path else self.path
        if path is None:
            raise ValueError("No archive path has been selected")
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
        require_valid(data)
        self.path = path
        self.data = data
        self.dirty = False
        return data

    @staticmethod
    def discover(directory: Path) -> list[Path]:
        """Find likely archive JSON files without assuming a repository layout."""
        directory = Path(directory)
        candidates = []
        for path in directory.rglob("*.json"):
            if any(part in {".git", ".backups", "node_modules"} for part in path.parts):
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, json.JSONDecodeError):
                continue
            if isinstance(data, dict) and all(
                isinstance(data.get(name), list) for name in COLLECTIONS
            ):
                candidates.append(path)
        return sorted(candidates)

    def save(self, path: Path | None = None) -> Path:
        path = Path(path) if path else self.path
        if path is None:
            raise ValueError("No archive path has been selected")
        require_valid(self.data)
        if path.exists():
            create_backup(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(self.data, ensure_ascii=False, indent=2) + "\n"
        temp_name: str | None = None
        try:
            with NamedTemporaryFile(
                "w",
                encoding="utf-8",
                dir=path.parent,
                prefix=f".{path.name}.",
                suffix=".tmp",
                delete=False,
            ) as handle:
                temp_name = handle.name
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_name, path)
            temp_name = None
        finally:
            if temp_name:
                try:
                    os.unlink(temp_name)
                except FileNotFoundError:
                    pass
        self.path = path
        self.dirty = False
        return path

    def mark_dirty(self) -> None:
        self.dirty = True
