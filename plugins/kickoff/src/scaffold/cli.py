"""Look at the place for a new project, or check or copy the finished one. Never changes it."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import check, fresh, look


def _check(folder: Path) -> tuple[list[str], int]:
    problems, warnings = check.run(folder)
    lines = [f"Checked {folder}"]
    if problems:
        lines += ["", "Fix:", *(f"- {p}" for p in problems)]
    if warnings:
        lines += ["", "Look at:", *(f"- {w}" for w in warnings)]
    if not problems and not warnings:
        lines.append("No problems found.")
    return lines, 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):  # legacy Windows code pages can't print every name
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(prog="kickoff", description=__doc__)
    parser.add_argument("command", choices=("look", "fresh", "check"))
    parser.add_argument("folder", nargs="?", default=".", help="the project folder")
    args = parser.parse_args(argv)
    folder = Path(args.folder).expanduser().resolve()
    if args.command == "look":
        lines, code = look.report(folder), 0
    elif not folder.is_dir():
        parser.error(f"no folder called {args.folder!r}")
    elif args.command == "check":
        lines, code = _check(folder)
    else:
        copy = fresh.copy(folder)
        if copy is None:
            parser.error(f"{args.folder!r} is not in a git repository")
        lines = [f"Copied what git would commit to {copy}", f"Delete afterwards: {copy.parent}"]
        code = 0
    print("\n".join(lines))
    return code
