"""The few read-only git questions that both commands ask."""

from __future__ import annotations

import subprocess
from pathlib import Path


def _git(folder: Path, *args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(folder), *args],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout if result.returncode == 0 else None


def root(folder: Path) -> Path | None:
    """The top folder of the repository that ``folder`` is in, if any."""
    out = _git(folder, "rev-parse", "--show-toplevel")
    return Path(out.rstrip("\n")).resolve() if out and out.strip() else None


def files(folder: Path) -> list[str] | None:
    """What git tracks or would add, relative to ``folder``.

    A repository inside this one is a single entry that ends with a slash.
    """
    out = _git(folder, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    if out is None:
        return None
    return sorted({name for name in out.split("\0") if name and (folder / name).exists()})
