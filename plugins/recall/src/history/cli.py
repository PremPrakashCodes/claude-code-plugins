"""Search past Claude Code sessions, or show one exchange in full."""

from __future__ import annotations

import argparse
import os
import shlex
import subprocess
import sys
import tempfile
import time
from datetime import datetime

from . import search, transcripts

# Limits keep the output short enough for Claude to read in one go.
_LIMIT = 8
_PROMPT_CHARS = 200
_REPLY_CHARS = 400
_SHOW_CHARS = 12_000
_LATER_PROMPTS = 3

# Scratch folders hold experiments and automated runs, not projects.
_TEMP_DIRS = tuple({os.path.realpath(d) for d in (tempfile.gettempdir(), "/tmp")})


class _Projects:
    """Tells which folders belong to the same project."""

    def __init__(self) -> None:
        self._keys: dict[str, str] = {}

    def key(self, folder: str) -> str:
        if folder not in self._keys:
            self._keys[folder] = self._repository(folder) or os.path.realpath(folder)
        return self._keys[folder]

    @staticmethod
    def _repository(folder: str) -> str:
        """The shared git folder, which is the same for all worktrees of a repository."""
        if not os.path.isdir(folder):
            return ""
        try:
            result = subprocess.run(
                ["git", "-C", folder, "rev-parse", "--git-common-dir"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                encoding="utf-8",
                errors="replace",
                timeout=5,
            )
        except (OSError, subprocess.SubprocessError):
            return ""
        path = result.stdout.strip()
        if result.returncode != 0 or not path:
            return ""
        return os.path.realpath(os.path.join(folder, path))


def _is_temp(folder: str) -> bool:
    real = os.path.realpath(folder)
    return any(real == d or real.startswith(d + os.sep) for d in _TEMP_DIRS)


def _day(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp).strftime("%d %b %Y") if timestamp else "unknown date"


def _resume(session: transcripts.Session) -> str:
    """Sessions can only be resumed from the folder they started in."""
    return f"cd {shlex.quote(session.cwd)} && claude --resume {session.id}"


def _find(terms: list[str], everywhere: bool, days: int | None) -> list[str]:
    since = time.time() - days * 86400 if days else 0.0
    current = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    sessions = transcripts.load(transcripts.projects_dir(), since, skip=current)
    projects = _Projects()
    here = projects.key(os.getcwd())
    own = [s for s in sessions if projects.key(s.cwd) == here]
    others = [s for s in sessions if projects.key(s.cwd) != here and not _is_temp(s.cwd)]
    scope = own + others if everywhere else own

    matches = search.search(scope, terms)
    top = search.best(matches, _LIMIT)
    times = [e.at for s in scope for e in s.exchanges if e.at]
    reach = f", back to {_day(min(times))}" if times else ""
    where = "all projects" if everywhere else "this project"
    lines = [f"Searched {len(scope)} past sessions in {where}{reach}."]
    lines.append(f"{len(matches)} matches, best {len(top)} shown." if top else "No matches.")
    if not everywhere:
        elsewhere = len(search.search(others, terms))
        if elsewhere:
            lines.append(f"Other projects have {elsewhere} matches (--all).")
    for match in top:
        session, exchange = match.session, match.exchange
        name = os.path.basename(os.path.normpath(session.cwd)) if session.cwd else "unknown"
        lines += [
            "",
            f"## {session.id[:8]}:{exchange.number} | {_day(exchange.at)} | {name} | "
            f"{session.title or 'untitled session'}",
            f"Found: {', '.join(match.terms)}",
            f"Asked: {search.excerpt(exchange.prompt, match.terms, _PROMPT_CHARS)}",
        ]
        if exchange.replies:
            lines.append(f"Reply: {search.excerpt(exchange.reply, match.terms, _REPLY_CHARS)}")
        lines.append(f"Resume: {_resume(session)}")
    return lines


def _show(reference: str) -> list[str] | None:
    prefix, _, number = reference.partition(":")
    session = transcripts.find(transcripts.projects_dir(), prefix)
    exchanges = session.exchanges if session else []
    index = next((i for i, e in enumerate(exchanges) if str(e.number) == number), None)
    if session is None or index is None:
        return None
    exchange = exchanges[index]
    reply = exchange.reply or "(no reply)"
    if len(reply) > _SHOW_CHARS:  # the conclusion is at the end
        reply = f"(start not shown)\n...{reply[-_SHOW_CHARS:]}"
    lines = [
        f"{session.title or 'untitled session'} | {_day(exchange.at)} | {session.cwd}",
        f"Resume: {_resume(session)}",
        "",
        "## Asked",
        "",
        search.excerpt(exchange.prompt, [], _SHOW_CHARS // 4),
        "",
        "## Reply",
        "",
        reply,
    ]
    later = exchanges[index + 1 : index + 1 + _LATER_PROMPTS]
    if later:
        lines += ["", "## Asked next", ""]
        lines += [
            f"- {session.id[:8]}:{e.number} {search.excerpt(e.prompt, [], _PROMPT_CHARS)}"
            for e in later
        ]
    return lines


def _days(text: str) -> int:
    days = int(text)
    if not 1 <= days <= 36500:
        raise ValueError
    return days


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):  # legacy Windows code pages can't print every title
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(prog="recall", description=__doc__)
    parser.add_argument("terms", nargs="*", help="words or quoted phrases to look for")
    parser.add_argument("--all", action="store_true", help="search every project")
    parser.add_argument("--days", type=_days, metavar="N", help="only the last N days")
    parser.add_argument(
        "--show", nargs="+", metavar="ID", help="show results in full, such as 1a2b3c4d:5"
    )
    args = parser.parse_args(argv)
    if args.show:
        lines = []
        for reference in args.show:
            shown = _show(reference)
            if shown is None:
                parser.error(f"no result called {reference!r}")
            lines += ["", "---", "", *shown] if lines else shown
    elif any(t.strip() for t in args.terms):
        lines = _find(args.terms, args.all, args.days)
    else:
        parser.error("give at least one word to look for")
    print("\n".join(lines))
    return 0
