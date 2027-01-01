"""Copy what git would commit into a new temporary folder, like a fresh clone before any commit."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from . import git


def copy(folder: Path) -> Path | None:
    """The new folder, or None if ``folder`` is not in a git repository."""
    files = git.files(folder)
    if files is None:
        return None
    target = Path(tempfile.mkdtemp(prefix="kickoff-")).resolve() / folder.name
    target.mkdir()
    for name in files:
        source = folder / name
        if name.endswith("/") or (source.is_dir() and not source.is_symlink()):
            continue  # another repository; the check reports it
        (target / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target / name, follow_symlinks=False)
    return target
