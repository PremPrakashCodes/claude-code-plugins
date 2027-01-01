"""Decides what may be deleted. Scanning and cleaning both ask here, so they always agree."""

from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import dataclass, replace
from pathlib import Path

from . import records

_NODE = ("package.json",)
_PYTHON = ("pyproject.toml", "requirements.txt", "setup.py", "Pipfile")
_GRADLE = ("build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts")

# Folder name -> the files beside it that show what it is, and how it comes back.
# "dist" and the like are left out, because people also keep their own files there.
_ARTIFACTS: dict[str, tuple[tuple[str, ...], str]] = {
    "node_modules": (_NODE, "install the packages again"),
    ".next": (_NODE, "the next build"),
    ".nuxt": (_NODE, "the next build"),
    ".svelte-kit": (_NODE, "the next build"),
    ".parcel-cache": (_NODE, "the next build"),
    ".turbo": (_NODE, "the next build"),
    ".venv": (_PYTHON, "create it and install the packages again"),
    "venv": (_PYTHON, "create it and install the packages again"),
    ".tox": (("tox.ini", "pyproject.toml", "setup.cfg"), "the next tox run"),
    ".nox": (("noxfile.py",), "the next nox run"),
    "target": (("Cargo.toml", "pom.xml"), "the next build"),
    "build": (_GRADLE, "the next build"),
    ".gradle": (_GRADLE, "the next build"),
    "Pods": (("Podfile",), "pod install"),
    ".build": (("Package.swift",), "the next build"),
    ".dart_tool": (("pubspec.yaml",), "flutter pub get or dart pub get"),
}

# Common names that people also use for their own files. Only git can tell what is in them.
_COMMON = {"build", "target"}
_DATABASES = (".db", ".sqlite", ".sqlite3")

# Installed programs and personal media, where a matching folder is not a project's.
_SKIPPED = {
    "AppData",
    "Applications",
    "Library",
    "Movies",
    "Music",
    "Pictures",
    "Program Files",
    "Program Files (x86)",
    "node_modules",
}


@dataclass(frozen=True)
class Item:
    path: Path
    label: str
    restore: str
    project: Path | None = None  # only for build folders
    processes: tuple[str, ...] = ()  # must not run while it is deleted
    keep_folder: bool = False  # delete only what is inside


def _cache_root() -> Path:
    home = Path.home()
    if sys.platform == "darwin":
        return home / "Library" / "Caches"
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA") or home / "AppData" / "Local")
    return Path(os.environ.get("XDG_CACHE_HOME") or home / ".cache")


def caches() -> list[Item]:
    """The known caches in their default places, whether or not they exist.

    Caches that running programs or installed tools link into, such as those of npx, uv, and
    pnpm, are missing on purpose. See ``tools.py``.
    """
    home, root = Path.home(), _cache_root()
    windows = os.name == "nt"
    developer = home / "Library" / "Developer" / "Xcode"
    downloads = "downloaded again when needed"
    found = [
        (root / "npm-cache" if windows else home / ".npm", "_cacache", "npm cache", downloads),
        (
            root / "Yarn" if windows else root,
            "Cache" if windows else "yarn",
            "Yarn cache",
            downloads,
        ),
        (root / "pip" if windows else root, "Cache" if windows else "pip", "pip cache", downloads),
        (root, "go-build", "Go build cache", "the next build, which is slower once"),
        (home / ".cargo" / "registry", "cache", "Cargo downloads", downloads),
        (home / ".cargo" / "registry", "src", "Cargo sources", downloads),
        (home / ".gradle", "caches", "Gradle cache", f"{downloads}; stop Gradle and the IDE first"),
        (root, "ms-playwright", "Playwright browsers", "npx playwright install"),
        (home / ".cache", "puppeteer", "Puppeteer browsers", "npx puppeteer browsers install"),
        (
            home / ".cache" / "huggingface",
            "hub",
            "Hugging Face models and datasets",
            "downloaded again when needed, which can take long",
        ),
    ]
    if sys.platform == "darwin":
        found += [
            (root, "CocoaPods", "CocoaPods cache", downloads),
            (developer, "DerivedData", "Xcode build files", "the next build; close Xcode first"),
            (
                developer,
                "iOS DeviceSupport",
                "Xcode device support",
                "copied again when the device is connected",
            ),
        ]
    items = [Item(folder / name, label, restore) for folder, name, label, restore in found]
    return [replace(i, processes=("Xcode",)) if i.path.parent == developer else i for i in items]


def apps() -> list[Item]:
    """Caches of well-known apps, in their default places.

    Only apps known to keep nothing else there. JetBrains, for example, has its local history in
    its cache folder, so deleting every cache would lose work.
    """
    root = _cache_root()
    if sys.platform == "darwin":
        support = Path.home() / "Library" / "Application Support"
        found = [
            (root / "Google" / "Chrome", "Chrome", "Google Chrome"),
            (root / "BraveSoftware" / "Brave-Browser", "Brave", "Brave Browser"),
            (root / "Microsoft Edge", "Edge", "Microsoft Edge"),
            (root / "Firefox", "Firefox", "firefox"),
            (root / "com.spotify.client", "Spotify", "Spotify"),
            (support / "Code" / "Cache", "VS Code", "Code"),
            (support / "Code" / "CachedData", "VS Code compiled code", "Code"),
            (support / "Slack" / "Cache", "Slack", "Slack"),
            (support / "discord" / "Cache", "Discord", "Discord"),
        ]
    elif os.name == "nt":
        found = []
    else:
        found = [
            (root / "google-chrome", "Chrome", "chrome"),
            (root / "chromium", "Chromium", "chromium"),
            (root / "BraveSoftware" / "Brave-Browser", "Brave", "brave"),
            (root / "microsoft-edge", "Edge", "msedge"),
            (root / "mozilla" / "firefox", "Firefox", "firefox"),
            (root / "spotify", "Spotify", "spotify"),
        ]
    return [
        Item(path, label, "filled again as you use the app", processes=(process,))
        for path, label, process in found
    ]


def trash() -> Item | None:
    """The user's Trash, or None on Windows, where it isn't a plain folder."""
    if os.name == "nt":
        return None
    home = Path.home()
    mac = sys.platform == "darwin"
    path = home / ".Trash" if mac else home / ".local" / "share" / "Trash"
    return Item(path, "Trash", "never", keep_folder=True)


def running(item: Item) -> bool:
    """Whether a program that uses the folder is open. Also true if that can't be told."""
    # On macOS, pgrep leaves out the app that Claude Code runs in, unless it gets -a.
    options = ["-a", "-x"] if sys.platform == "darwin" else ["-x"]
    for name in item.processes:
        try:
            result = subprocess.run(
                ["pgrep", *options, name],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=10,
            )
        except (OSError, subprocess.SubprocessError):
            return True
        if result.returncode != 1:  # 1 means that nothing matched
            return True
    return False


def _installed(folder: Path) -> bool:
    """Whether the folder is a Python or Conda environment, whose contents belong together."""
    return (folder / "pyvenv.cfg").is_file() or (folder / "conda-meta").is_dir()


def skipped(folder: Path) -> bool:
    """Whether to stay out of this folder: hidden, installed programs, or media."""
    name = folder.name
    return name.startswith(".") or name in _SKIPPED or name.endswith(".app") or _installed(folder)


def repository(folder: Path) -> Path | None:
    return next((p for p in (folder, *folder.parents) if (p / ".git").exists()), None)


def _only_ignored(path: Path, repo: Path) -> bool:
    """Whether git ignores everything in the folder: no tracked files, and no new ones either."""
    # Ignoring case, because on most Macs "Build" in git and "build" on the disk are the same.
    name = f":(literal,icase){path.relative_to(repo).as_posix()}"
    command = ["git", "-C", str(repo), "ls-files", "--cached", "--others", "--exclude-standard"]
    try:
        result = subprocess.run(
            [*command, "--", name],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=30,
            # Variables such as GIT_DIR would make git look at another repository.
            env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0 and not result.stdout


def _only_rebuildable(path: Path) -> bool:
    """Whether the files may go as far as version control can tell."""
    parents = (path.parent, *path.parent.parents)
    if any((p / name).exists() for p in parents for name in (".hg", ".svn", ".jj")):
        return False  # can't ask these
    repo = repository(path.parent)
    if repo is None:
        # Cargo marks its own folder. Nothing else tells a build from someone's files.
        return path.name not in _COMMON or (path / "CACHEDIR.TAG").is_file()
    return _only_ignored(path, repo)


def artifact(path: Path) -> Item | None:
    """The build folder at ``path``, or None if it doesn't look like one.

    Before deleting it, ask ``holds_work`` too, which takes longer.
    """
    beside, restore = _ARTIFACTS.get(path.name, ((), ""))
    parent = path.parent
    if not any((parent / name).is_file() for name in beside):
        return None
    if path.is_symlink() or not path.is_dir() or os.path.ismount(str(path)):
        return None
    if path.name in (".venv", "venv") and not (path / "pyvenv.cfg").is_file():
        return None
    home = Path.home().resolve()
    if parent == home:  # ~/.gradle, for example, has passwords in it
        return None
    if any(skipped(folder) for folder in (parent, *parent.parents)):
        return None
    if not _only_rebuildable(path):
        return None
    repo = repository(parent)
    # A repository of the home folder, as some keep for their settings, isn't the project.
    return Item(path, path.name, restore, repo if repo and repo != home else parent)


def holds_work(folder: Path) -> bool:
    """Whether a build folder has something in it that may exist nowhere else.

    That is another repository or worktree, such as an editable install in ``.venv/src``, a
    development database, or another disk. Also true if a part can't be read.
    """
    # Swift clones the packages it downloads.
    downloads = folder / "checkouts" if folder.name == ".build" else None
    try:
        device = os.lstat(str(folder)).st_dev
        todo = [str(folder)]
        while todo:
            with os.scandir(todo.pop()) as entries:
                for entry in entries:
                    if entry.name == ".git":
                        return True
                    if entry.is_dir(follow_symlinks=False):
                        if os.lstat(entry.path).st_dev != device:
                            return True
                        if downloads is None or entry.path != str(downloads):
                            todo.append(entry.path)
                    elif folder.name in _COMMON and entry.name.lower().endswith(_DATABASES):
                        return True
    except OSError:
        return True
    return False


def exact(path: Path) -> bool:
    """Whether the path is spelled as on the disk. Otherwise "library" would pass for "Library"."""
    home = Path.home().resolve()
    try:
        return all(
            p.name in os.listdir(str(p.parent))
            for p in (path, *path.parents)
            if p != p.parent and p != home and p not in home.parents
        )
    except OSError:
        return False


def identify(path: Path) -> Item | None:
    """What may be deleted at ``path``, or None."""
    path = Path(os.path.abspath(str(path)))
    if records.protected(path):
        return None
    known_trash = trash()
    for known in [*caches(), *apps(), *([known_trash] if known_trash else [])]:
        if path == known.path:
            # Unlike Path.is_dir(), these don't raise when macOS denies access.
            real = os.path.isdir(str(path)) and not os.path.islink(str(path))
            return known if real else None
    path = path.parent.resolve() / path.name
    item = artifact(path)
    return item if item and exact(path) and not holds_work(path) else None
