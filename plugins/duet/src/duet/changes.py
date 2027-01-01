"""Tell which files of a repository changed between two moments."""

from __future__ import annotations

import os
import subprocess
from typing import Dict, Tuple

# Path to git's status code, modification time, and size.
Snapshot = Dict[str, Tuple[str, int, int]]


def _git(folder: str, *args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", "--no-optional-locks", "-C", folder, *args],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=60,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return os.fsdecode(result.stdout) if result.returncode == 0 else None


def repository(folder: str) -> str:
    """The top folder of the repository, or an empty string outside one."""
    return (_git(folder, "rev-parse", "--show-toplevel") or "").rstrip("\r\n")


def head(root: str) -> str:
    """The current commit, or an empty string before the first one."""
    return (_git(root, "rev-parse", "--verify", "--quiet", "HEAD") or "").strip()


def snapshot(root: str) -> Snapshot | None:
    """Every file that differs from the last commit, or None when git fails."""
    output = _git(root, "status", "--porcelain", "-z", "--untracked-files=all", "--no-renames")
    if output is None:
        return None
    files = {}
    for entry in filter(None, output.split("\0")):
        code, path = entry[:2], entry[3:]
        try:
            stat = os.lstat(os.path.join(root, path))
            files[path] = (code, stat.st_mtime_ns, stat.st_size)
        except OSError:
            files[path] = (code, 0, 0)
    return files


def compare(before: Snapshot, after: Snapshot) -> list[str]:
    """One line per changed file. Files that were already modified count if touched again."""
    lines = []
    for path in sorted(before.keys() | after.keys()):
        if before.get(path) == after.get(path):
            continue
        if path not in after:
            what = "removed" if before[path][0] == "??" else "back to the last commit"
        elif "D" in after[path][0]:
            what = "deleted"
        elif after[path][0] == "??" and path not in before:
            what = "new"
        else:
            what = "modified"
        lines.append(f"{path} ({what})")
    return lines
