"""Check a new project for the mistakes that are easy to make and annoying to undo."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path, PurePosixPath

from . import git

_LARGE = 5 * 1024 * 1024
_README_MIN = 200  # characters

# Folders that tools create again. A file inside one should never be committed.
_GENERATED = {
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".next",
    ".nuxt",
    ".svelte-kit",
    ".turbo",
    ".gradle",
    ".dart_tool",
}
_EXAMPLES = (".example", ".sample", ".template", ".dist")
_SECRET = re.compile(r"(\.env(\..+)?|.+\.(pem|key|p12|pfx|keystore|jks)|id_(rsa|ed25519|ecdsa))")
# Vite and Next.js projects commit these, with defaults that are not secret.
_SHARED_ENV = (".env.development", ".env.test")
_LOCKFILES = {
    "package.json": (
        "package-lock.json",
        "npm-shrinkwrap.json",
        "pnpm-lock.yaml",
        "yarn.lock",
        "bun.lock",
        "bun.lockb",
    ),
    "Cargo.toml": ("Cargo.lock",),
    "Gemfile": ("Gemfile.lock",),
    "composer.json": ("composer.lock",),
    "pyproject.toml": ("uv.lock", "poetry.lock", "pdm.lock", "pylock.toml", "requirements.txt"),
}
# What generators and hurried people leave in a README.
_LEFTOVERS = re.compile(
    r"\bTODO\b|(?i:lorem ipsum|bootstrapped with|this template (provides|should help)|"
    r"everything you need to build a svelte project)"
)


def _walk(folder: Path) -> list[str]:
    """All files, for a project without git. Generated folders are skipped."""
    found = []
    for base, folders, names in os.walk(folder):
        folders[:] = [f for f in folders if f not in _GENERATED and f != ".git"]
        found += [(Path(base) / name).relative_to(folder).as_posix() for name in names]
    return sorted(found)


def _is_secret(name: str) -> bool:
    return bool(_SECRET.fullmatch(name)) and not name.endswith(_EXAMPLES)


def _committable(files: list[str]) -> tuple[list[str], list[str]]:
    """Problems and warnings about what git would commit."""
    problems, warnings = [], []
    generated = set()
    for name in files:
        parts = PurePosixPath(name).parts
        index = next((i for i, part in enumerate(parts) if part in _GENERATED), None)
        if index is not None:
            generated.add("/".join(parts[: index + 1]))
        elif name.endswith("/"):
            problems.append(f"{name} is its own git repository. Remove its .git folder.")
        elif parts[-1] in _SHARED_ENV:
            warnings.append(f"Git would commit {name}. Make sure that it holds no secrets.")
        elif _is_secret(parts[-1]):
            problems.append(f"{name} may hold secrets and is not ignored by git.")
    problems += [f"{name}/ is generated and is not ignored by git." for name in sorted(generated)]
    return problems, warnings


def _readme(folder: Path) -> tuple[list[str], list[str]]:
    path = next((p for p in sorted(folder.iterdir()) if p.name.lower().startswith("readme")), None)
    if path is None or not path.is_file():
        return ["There is no README."], []
    text = path.read_text(encoding="utf-8", errors="replace")
    warnings = []
    if len(text.strip()) < _README_MIN:
        warnings.append(f"{path.name} is very short. Does it say how to set up and run this?")
    leftover = _LEFTOVERS.search(text)
    if leftover:
        warnings.append(f'{path.name} still has template text: "{leftover.group()}".')
    return [], warnings


def _needs_no_lockfile(path: Path) -> bool:
    """A package.json without dependencies has nothing to lock."""
    if path.name != "package.json":
        return False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    keys = ("dependencies", "devDependencies", "optionalDependencies", "workspaces")
    return isinstance(data, dict) and not any(data.get(key) for key in keys)


def _lockfiles(folder: Path, files: list[str], top: Path) -> tuple[list[str], list[str]]:
    """Every manifest needs one lockfile, next to it or, in a workspace, further up."""
    problems, warnings = [], []
    present = set(files)
    for name in files:
        path = PurePosixPath(name)
        options = _LOCKFILES.get(path.name)
        if not options:
            continue
        here = [o for o in options if (path.parent / o).as_posix() in present]
        if path.name == "package.json" and len(here) > 1:
            problems.append(f"{name} has more than one lockfile: {', '.join(here)}.")
        if here or _needs_no_lockfile(folder / path):
            continue
        above = []
        for parent in (folder / path.parent).parents:
            if parent != top and top not in parent.parents:
                break
            above += [o for o in options if (parent / o).is_file()]
        if not above:
            warnings.append(f"{name} has no lockfile that git would commit.")
    return problems, warnings


def _env(folder: Path, files: list[str]) -> list[str]:
    """A local .env that nobody else would know about."""
    folders = {PurePosixPath(name).parent.as_posix() for name in files} | {"."}
    warnings = []
    for name in sorted(folders):
        local = folder / name
        if not any((local / env).is_file() for env in (".env", ".env.local")):
            continue
        if not any((local / f".env{end}").is_file() for end in _EXAMPLES):
            where = "the project folder" if name == "." else name
            warnings.append(f"There is a .env in {where}, but no .env.example that explains it.")
    return warnings


def run(folder: Path) -> tuple[list[str], list[str]]:
    """Return what must be fixed, and what is worth a look."""
    problems, warnings = [], []
    tracked = git.files(folder)
    if tracked is None:
        files, top = _walk(folder), folder
        warnings.append("Not a git repository, so what git would commit was not checked.")
    else:
        files, top = tracked, git.root(folder) or folder
        found = _committable(files)
        problems += found[0]
        warnings += found[1]
        if not any((p / ".gitignore").is_file() for p in {folder, top}):
            problems.append("There is no .gitignore.")
    files = [f for f in files if not _GENERATED.intersection(PurePosixPath(f).parts)]

    for found in (_readme(folder), _lockfiles(folder, files, top)):
        problems += found[0]
        warnings += found[1]
    warnings += _env(folder, files)
    for name in files:
        path = folder / name
        if path.is_file() and path.stat().st_size > _LARGE:
            warnings.append(f"{name} is larger than 5 MB.")
    return problems, warnings
