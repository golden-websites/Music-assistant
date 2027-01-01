"""Timestamped, local backup helpers."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from shutil import copy2


def create_backup(path: Path, backup_dir: Path | None = None) -> Path:
    """Create a timestamped backup and return its path."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(path)
    target_dir = Path(backup_dir) if backup_dir else path.parent / ".backups"
    target_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    target = target_dir / f"{path.stem}.{stamp}{path.suffix}.bak"
    copy2(path, target)
    return target
