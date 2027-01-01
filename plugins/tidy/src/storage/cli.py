"""List caches and build files that can be made again, or delete the ones named."""

from __future__ import annotations

import argparse
import os
import shlex
import shutil
import sys
import time
from pathlib import Path

from . import records, rules, scan, tools

_IDLE_DAYS = 30
_HISTORY = 50
_SMALL = 50 * 1000 * 1000  # less is only counted, to keep the list short


def _human(size: float) -> str:
    for unit in ("B", "KB", "MB"):
        if size < 999.5:
            return f"{size:.0f} {unit}"
        size /= 1000
    return f"{size:.1f} GB"


def _free(path: Path) -> str:
    usage = shutil.disk_usage(str(path))
    return f"{_human(usage.free)} free of {_human(usage.total)}"


def _section(title: str, sized: list[tuple[int, rules.Item, str]]) -> list[str]:
    """The items from large to small, with the small ones only counted."""
    shown = sorted((s for s in sized if s[0] >= _SMALL), key=lambda s: -s[0])
    small = [s[0] for s in sized if s[0] < _SMALL]
    lines = ["", f"## {title}: {_human(sum(s[0] for s in sized))}", ""]
    for size, item, used in shown:
        lines.append(f"- {_human(size)} | {item.label}{used} | comes back: {item.restore}")
        lines.append(f"  {shlex.quote(str(item.path))}")
    if small:
        lines.append(f"- {len(small)} under {_human(_SMALL)} not listed, {_human(sum(small))}")
    return lines if sized else [*lines, "Nothing found."]


def _caches() -> list[str]:
    found = [c for c in rules.caches() if rules.identify(c.path)]
    return _section("Developer caches", [(scan.size(c.path), c, "") for c in found])


def _apps() -> list[str]:
    found = [a for a in rules.apps() if rules.identify(a.path)]
    sized = [
        (scan.size(a.path), a, " | open now, close it first" if rules.running(a) else "")
        for a in found
    ]
    return _section("App caches", sized)


def _trash() -> list[str]:
    item = rules.trash()
    if item is None or rules.identify(item.path) is None:
        return []
    lines = ["", "## Trash (the user's own files, which can't be brought back)", ""]
    try:
        # On Linux, the Trash has the files in one folder and notes about them in another.
        files = item.path if sys.platform == "darwin" else item.path / "files"
        count = len(os.listdir(str(files))) if os.path.isdir(str(files)) else 0
    except OSError:
        return [*lines, "No permission to look. The user can empty it in Finder."]
    if not count:
        return [*lines, "Empty."]
    size = _human(scan.size(item.path))
    return [*lines, f"- {size} | {count} items", f"  {shlex.quote(str(item.path))}"]


def _projects(root: Path, idle: int) -> list[str]:
    now = time.time()
    used: dict[Path, float] = {}
    old, recent = [], []
    for item in scan.artifacts(root):
        project = item.project or item.path.parent
        if project not in used:
            used[project] = scan.last_used(project)
        days = max(0, int((now - used[project]) / 86400))
        entry = (scan.size(item.path), item, f" | project last changed {days} days ago")
        (old if days >= idle else recent).append(entry)
    lines = _section(f"Projects in {root}, unchanged for {idle} days or more", old)
    if recent:
        total = _human(sum(r[0] for r in recent))
        lines.append(
            f"- {len(recent)} in projects changed since then, {total} (--idle 0 lists them)"
        )
    return lines


def _tools() -> list[str]:
    lines = []
    for label, path, command in tools.folders():
        size = scan.size(path)
        if size >= _SMALL:
            lines.append(f"- {_human(size)} | {label} | `{command}`")
    lines += [f"- Docker {line}" for line in tools.docker()]
    title = "## Only through the tool itself (total size; may free less)"
    return ["", title, "", *(lines or ["Nothing found."])]


def _scan(root: Path, idle: int, only: str | None) -> list[str]:
    lines = [f"Disk: {_free(root)}"]
    kept = records.kept()
    if kept:
        lines += ["", "Left out, because the user keeps them:", *(f"- {path}" for path in kept)]
    if only in (None, "caches"):
        lines += _caches()
    if only in (None, "apps"):
        lines += _apps()
    if only in (None, "projects"):
        lines += _projects(root, idle)
    if only in (None, "tools"):
        lines += _tools()
    if only in (None, "trash"):
        lines += _trash() or ["", "Trash: none found."]
    return lines


def _delete(item: rules.Item) -> bool:
    """Deletes the folder or what is in it, and tells whether nothing is left."""
    if not item.keep_folder:
        shutil.rmtree(str(item.path), ignore_errors=True)
        return not item.path.exists()
    try:
        for entry in list(os.scandir(str(item.path))):
            if entry.is_dir(follow_symlinks=False):
                shutil.rmtree(entry.path, ignore_errors=True)
            else:
                try:
                    os.unlink(entry.path)
                except OSError:
                    continue  # counted as left over below
        return not os.listdir(str(item.path))
    except OSError:
        return False


def _clean(paths: list[str]) -> tuple[list[str], int]:
    """Deletes all of them, or nothing if one is not allowed."""
    items = {path: rules.identify(Path(path).expanduser()) for path in paths}
    refused = [path for path, item in items.items() if item is None]
    if refused:
        lines = [
            "Nothing was deleted. Not a known cache or build folder, or it may hold other work,",
            "or it is on the keep list:",
        ]
        return [*lines, *(f"- {path}" for path in refused)], 1
    allowed = {item.path: item for item in items.values() if item}
    in_use = [item for item in allowed.values() if rules.running(item)]
    if in_use:
        lines = ["Nothing was deleted. Close these apps first:"]
        return [*lines, *(f"- {item.label}: {item.path}" for item in in_use)], 1
    lines, freed, code = [], 0, 0
    at_first = shutil.disk_usage(str(Path.home())).free
    for path, item in allowed.items():
        before = scan.size(path)
        done = _delete(item)
        freed += max(0, before - (0 if done else scan.size(path)))
        records.add_history(
            f"{_human(before)} | {'deleted' if done else 'partly deleted'} | {path}"
        )
        if not done:
            code = 1
            lines.append(f"- Not fully deleted, in use or no permission: {path}")
        else:
            lines.append(f"- Deleted {_human(before)}: {path}")
    change = f"Free space went from {_human(at_first)} to {_free(Path.home())}."
    return [*lines, "", f"Deleted about {_human(freed)}. {change}"], code


def _keep(paths: list[str], remove: bool) -> tuple[list[str], int]:
    """Protects the paths and everything in them, or stops doing so."""
    old = records.kept()
    chosen = [Path(os.path.realpath(os.path.expanduser(path))) for path in paths]
    # A misspelled path would seem protected without being so.
    known = [path in old if remove else path.exists() and rules.exact(path) for path in chosen]
    wrong = [path for path, ok in zip(paths, known) if not ok]
    if wrong:
        reason = (
            "Not on the list" if remove else "No such file or folder; check upper and lower case"
        )
        return [f"Nothing was changed. {reason}:", *(f"- {path}" for path in wrong)], 1
    new = [path for path in old if path not in chosen] if remove else [*old, *chosen]
    if new != old:
        records.save_kept(new)
    return ["Never deleted:", *(f"- {path}" for path in sorted(set(new)))] if new else [
        "Nothing is on the list."
    ], 0


def _days(text: str) -> int:
    days = int(text)
    if not 0 <= days <= 36500:
        raise ValueError
    return days


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):  # legacy Windows code pages can't print every name
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(prog="tidy", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    look = commands.add_parser("scan", help="list what can be deleted; changes nothing")
    look.add_argument("folder", nargs="?", default="~", help="where the projects are")
    look.add_argument(
        "--idle", type=_days, default=_IDLE_DAYS, metavar="DAYS", help="unchanged for this long"
    )
    look.add_argument(
        "--only", choices=("caches", "apps", "projects", "tools", "trash"), help="only this group"
    )
    clean = commands.add_parser("clean", help="delete folders that the scan listed")
    clean.add_argument("paths", nargs="+", metavar="PATH")
    keep = commands.add_parser("keep", help="never delete these paths, or list them")
    keep.add_argument("paths", nargs="*", metavar="PATH")
    keep.add_argument("--remove", action="store_true", help="take them off the list")
    commands.add_parser("history", help="list what was deleted")
    args = parser.parse_args(argv)
    try:
        return _run(args, parser)
    except (OSError, ValueError) as error:  # such as an unreadable keep list
        print(f"Stopped: {error}", file=sys.stderr)
        return 1


def _run(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    if args.command == "clean":
        lines, code = _clean(args.paths)
    elif args.command == "keep":
        lines, code = _keep(args.paths, args.remove)
    elif args.command == "history":
        lines, code = records.history()[-_HISTORY:] or ["Nothing was deleted yet."], 0
    else:
        root = Path(args.folder).expanduser().resolve()
        if not root.is_dir():
            parser.error(f"no folder called {args.folder!r}")
        lines, code = _scan(root, args.idle, args.only), 0
    print("\n".join(lines))
    return code
