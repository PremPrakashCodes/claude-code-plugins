"""Finds and measures what may be deleted. Only reads."""

from __future__ import annotations

import os
from collections import Counter
from pathlib import Path
from typing import Iterator

from . import records, rules


def _entries(folder: Path) -> list[os.DirEntry[str]]:
    try:
        with os.scandir(str(folder)) as found:
            return list(found)
    except OSError:  # no permission, or just deleted
        return []


def _is_folder(entry: os.DirEntry[str]) -> bool:
    try:
        return entry.is_dir(follow_symlinks=False)
    except OSError:
        return False


def size(folder: Path) -> int:
    """The bytes that deleting the folder frees.

    A file that is also linked from elsewhere, as pnpm does, stays on the disk and counts as 0.
    """
    total = 0
    links: Counter[tuple[int, int]] = Counter()
    todo = [folder]
    while todo:
        for entry in _entries(todo.pop()):
            if _is_folder(entry):
                todo.append(Path(entry.path))
                continue
            try:
                info = entry.stat(follow_symlinks=False)
            except OSError:
                continue
            if info.st_nlink > 1:
                key = (info.st_dev, info.st_ino)
                links[key] += 1
                if links[key] < info.st_nlink:
                    continue
            blocks = getattr(info, "st_blocks", None)  # not on Windows
            total += info.st_size if blocks is None else blocks * 512
    return total


def artifacts(root: Path) -> Iterator[rules.Item]:
    """Build folders of the projects in ``root``. Doesn't enter links or other disks."""
    todo = [root]
    while todo:
        for entry in _entries(todo.pop()):
            if not _is_folder(entry):
                continue
            path = Path(entry.path)
            item = rules.artifact(path)
            if item:
                if not records.protected(path) and not rules.holds_work(path):
                    yield item
            elif not rules.skipped(path) and not os.path.ismount(entry.path):
                todo.append(path)


def last_used(project: Path) -> float:
    """When a file of the project last changed, or its last commit or checkout."""
    newest = 0.0
    try:
        newest = (project / ".git" / "logs" / "HEAD").stat().st_mtime
    except OSError:
        pass  # no commits, or not a repository
    todo = [project]
    while todo:
        for entry in _entries(todo.pop()):
            if _is_folder(entry):
                path = Path(entry.path)
                if not rules.skipped(path) and rules.artifact(path) is None:
                    todo.append(path)
            elif entry.name != ".DS_Store":  # Finder writes it when you only look
                try:
                    newest = max(newest, entry.stat(follow_symlinks=False).st_mtime)
                except OSError:
                    continue
    return newest
