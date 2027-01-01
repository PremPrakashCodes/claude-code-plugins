"""Describe where a new project would go, and which tools this computer has."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import git

_MAX_ENTRIES = 30
_TIMEOUT = 10

# The arguments that print a version, where they are not just --version.
_TOOLS: dict[str, list[str]] = {
    "git": [],
    "node": [],
    "npm": [],
    "pnpm": [],
    "yarn": [],
    "bun": [],
    "deno": [],
    "python3": [],
    "python": [],
    "uv": [],
    "poetry": [],
    "go": ["version"],
    "cargo": [],
    "java": ["-version"],
    "mvn": [],
    "gradle": [],
    "dotnet": [],
    "ruby": [],
    "bundle": [],
    "php": [],
    "composer": [],
    "swift": [],
    "flutter": [],
    "elixir": [],
    "docker": [],
}

# Version managers often add tools to the user's shell only, where this script can't see them.
_MANAGERS = {
    "nvm": ("NVM_DIR", ".nvm"),
    "fnm": ("FNM_DIR", ".local/share/fnm"),
    "volta": ("VOLTA_HOME", ".volta"),
    "pyenv": ("PYENV_ROOT", ".pyenv"),
    "rbenv": ("RBENV_ROOT", ".rbenv"),
    "asdf": ("ASDF_DATA_DIR", ".asdf"),
    "mise": ("MISE_DATA_DIR", ".local/share/mise"),
    "sdkman": ("SDKMAN_DIR", ".sdkman"),
}


def _version(tool: str) -> str | None:
    """The version line, a note if the tool does not work, or None if it is missing."""
    path = shutil.which(tool)
    if not path:
        return None
    try:
        result = subprocess.run(
            [path, *(_TOOLS[tool] or ["--version"])],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            errors="replace",
            timeout=_TIMEOUT,
            # Asking for a version must not download a package manager.
            env={**os.environ, "COREPACK_ENABLE_NETWORK": "0"},
        )
    except (OSError, subprocess.SubprocessError):
        return "found, but it does not run"
    lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    if result.returncode != 0 or not lines:
        return "found, but it does not run"
    return next((line for line in lines if any(c.isdigit() for c in line)), lines[0])[:100]


def _uv_pythons() -> list[str]:
    """Python versions that uv can use. Most of them are not on the PATH."""
    path = shutil.which("uv")
    if not path:
        return []
    try:
        result = subprocess.run(
            [path, "python", "list", "--only-installed", "--offline"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            encoding="utf-8",
            errors="replace",
            timeout=_TIMEOUT,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    found = re.findall(r"^cpython-(\d+\.\d+)\.", result.stdout, re.MULTILINE)
    return sorted(set(found), key=lambda v: [int(part) for part in v.split(".")])


def _managers() -> list[str]:
    found = []
    for name, (variable, default) in _MANAGERS.items():
        folder = os.environ.get(variable) or os.path.join(os.path.expanduser("~"), default)
        if os.path.isdir(folder):
            found.append(name)
    return found


def _folder(folder: Path) -> list[str]:
    lines = [f"Folder: {folder}"]
    if folder.exists() and not folder.is_dir():
        return [*lines, "This is a file, not a folder."]
    if folder.is_dir():
        names = sorted(p.name + ("/" if p.is_dir() else "") for p in folder.iterdir())
        names = [n for n in names if n not in (".git/", ".DS_Store")]
        more = f", and {len(names) - _MAX_ENTRIES} more" if len(names) > _MAX_ENTRIES else ""
        shown = ", ".join(names[:_MAX_ENTRIES]) + more
        lines.append(f"Contains: {shown}" if names else "It is empty.")
    else:
        lines.append("It does not exist yet.")
    existing = next(p for p in (folder, *folder.parents) if p.is_dir())
    repository = git.root(existing)
    if repository is None:
        lines.append("Git: not in a repository")
    elif repository == folder:
        lines.append("Git: already a repository")
    else:
        lines.append(f"Git: inside the repository {repository}")
    return lines


def report(folder: Path) -> list[str]:
    with ThreadPoolExecutor(max_workers=8) as pool:
        versions = dict(zip(_TOOLS, pool.map(_version, _TOOLS)))
    lines = [*_folder(folder), "", "Tools:"]
    lines += [f"- {tool}: {version}" for tool, version in versions.items() if version]
    lines.append(f"Not found: {', '.join(t for t, v in versions.items() if not v) or 'none'}")
    pythons = _uv_pythons()
    if pythons:
        lines.append(f"Python versions through uv: {', '.join(pythons)}")
    managers = _managers()
    if managers:
        lines.append(
            f"Version managers: {', '.join(managers)}. They can add tools to the shell that are "
            "not listed here."
        )
    return lines
