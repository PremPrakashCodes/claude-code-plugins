"""What the user wants to keep, and what was deleted. Both are plain text in ~/.config/tidy."""

from __future__ import annotations

import os
import time
from pathlib import Path


def _folder() -> Path:
    return Path.home() / ".config" / "tidy"


def _keep_file() -> Path:
    return _folder() / "keep.txt"


def _history_file() -> Path:
    return _folder() / "history.txt"


def kept() -> list[Path]:
    """The protected paths. Raises OSError or ValueError if the list exists but can't be read."""
    try:
        text = _keep_file().read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    return [Path(line) for line in text.splitlines() if line.strip()]


def protected(path: Path) -> bool:
    """Whether the path, something in it, or a folder around it is to be kept."""
    real = Path(os.path.realpath(str(path)))
    return any(real == k or k in real.parents or real in k.parents for k in kept())


def save_kept(paths: list[Path]) -> None:
    _folder().mkdir(parents=True, exist_ok=True)
    # Replaced in one step, so that an interruption can't leave half a list.
    new = _keep_file().with_suffix(".new")
    new.write_text("".join(f"{p}\n" for p in sorted(set(paths))), encoding="utf-8")
    os.replace(str(new), str(_keep_file()))


def add_history(line: str) -> None:
    """Notes a deletion. A full disk or missing permission doesn't stop the cleanup."""
    try:
        _folder().mkdir(parents=True, exist_ok=True)
        with _history_file().open("a", encoding="utf-8") as file:
            file.write(f"{time.strftime('%Y-%m-%d %H:%M')} | {' '.join(line.splitlines())}\n")
    except (OSError, ValueError):
        pass


def history() -> list[str]:
    try:
        return _history_file().read_text(encoding="utf-8", errors="replace").splitlines()
    except FileNotFoundError:
        return []
