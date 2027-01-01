"""Print the commits and sessions of a period, grouped by project, for Claude to sum up."""

from __future__ import annotations

import argparse
import os
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from . import gitlog, sessions
from . import period as period_mod

# Limits keep the report short enough for Claude to read in one go.
_MAX_COMMITS = 40
_MAX_LINE_CHARS = 200
# Every prompt is shown, since a session often covers more than its title or first prompt.
# When the report gets longer than Claude Code shows at once, each prompt is cut shorter.
_MAX_REPORT_CHARS = 28_000
_PROMPT_CHARS = (400, 200, 100, 50)
_MAX_REPLY_CHARS = 300
_MAX_FILES = 10

# Uncommitted changes older than this are leftovers, unless the period itself goes back further.
_UNFINISHED_DAYS = 7


@dataclass
class Project:
    name: str
    repo: gitlog.Repo | None = None
    sessions: list[sessions.Session] = field(default_factory=list)


def _cut(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 3].rstrip() + "..."


def _folder_name(folder: str) -> str:
    if os.path.realpath(folder) == os.path.realpath(os.path.expanduser("~")):
        return "Home folder (no project)"
    return os.path.basename(os.path.normpath(folder))


def _is_unfinished(repo: gitlog.Repo, period: period_mod.Period) -> bool:
    """Whether uncommitted files changed recently enough to still be work in progress."""
    start = min(period.start, period.end - timedelta(days=_UNFINISHED_DAYS))
    recent = period_mod.Period(start, period.end)
    return any(recent.contains(changed) for changed in repo.changed_at)


def gather(
    period: period_mod.Period, cwd: str, here: bool, authors: list[str]
) -> tuple[list[Project], list[str]]:
    """The projects with something to report, and notes about what could not be read."""
    root = sessions.projects_dir()
    found = sessions.collect(root, period)
    located = {}

    def locate(folder: str) -> tuple[str, str] | None:
        if folder not in located:
            located[folder] = gitlog.locate(folder)
        return located[folder]

    def key(folder: str) -> str:
        repo = locate(folder)
        return repo[0] if repo else os.path.realpath(folder)

    folders = {cwd}
    if not here:
        folders |= sessions.known_folders(root)
        for session in found:
            folders |= session.folders
    projects: dict[str, Project] = {}
    for folder in sorted(folders):
        repo = locate(folder)
        if repo and repo[0] not in projects:
            data = gitlog.collect(repo[1], period, authors)
            projects[repo[0]] = Project(os.path.basename(repo[1]), data)
    for session in found:
        where = key(session.cwd)
        if here and where != key(cwd):
            continue
        projects.setdefault(where, Project(_folder_name(session.cwd))).sessions.append(session)

    ordered = sorted(projects.values(), key=lambda p: p.name.lower())
    notes = [f"{p.name}: {p.repo.problem}" for p in ordered if p.repo and p.repo.problem]
    active = [
        p
        for p in ordered
        if p.sessions or (p.repo and (p.repo.commits or _is_unfinished(p.repo, period)))
    ]
    return active, notes


def _session_lines(session: sessions.Session, prompt_chars: int) -> list[str]:
    day = datetime.fromtimestamp(session.started).strftime("%a %d %b")
    branch = f", branch {session.branch}" if session.branch else ""
    lines = [f"- {day}{branch}: {session.title or 'untitled session'}"]
    lines += [f"  - asked: {_cut(p, prompt_chars)}" for p in session.prompts]
    if session.reply:
        lines.append(f"  - Claude's last reply: {_cut(session.reply, _MAX_REPLY_CHARS)}")
    return lines


def render(period: period_mod.Period, projects: list[Project], notes: list[str]) -> str:
    report = ""
    for prompt_chars in _PROMPT_CHARS:
        report = _render(period, projects, notes, prompt_chars)
        if len(report) <= _MAX_REPORT_CHARS:
            break
    return report


def _render(
    period: period_mod.Period, projects: list[Project], notes: list[str], prompt_chars: int
) -> str:
    lines = [f"Period: {period.start:%a %d %b %Y %H:%M} to {period.end:%a %d %b %Y %H:%M}"]
    if not projects:
        lines += ["", "No commits or sessions found."]
    for project in projects:
        lines += ["", f"## {project.name}"]
        repo = project.repo
        if repo and repo.commits:
            lines += ["", f"Commits ({len(repo.commits)}):"]
            lines += [f"- {_cut(c, _MAX_LINE_CHARS)}" for c in repo.commits[-_MAX_COMMITS:]]
            if len(repo.commits) > _MAX_COMMITS:
                lines.append(f"- ({len(repo.commits) - _MAX_COMMITS} earlier commits not shown)")
        if repo and repo.uncommitted:
            branch = f" on {repo.branch}" if repo.branch else ""
            count = len(repo.uncommitted)
            when = ""
            if repo.changed_at:
                when = f", last changed {datetime.fromtimestamp(repo.changed_at[0]):%a %d %b}"
            lines += ["", f"Uncommitted right now: {count} changed file(s){branch}{when}"]
            lines += [
                f"- {_cut(' '.join(path.split()), _MAX_LINE_CHARS)}"
                for path in repo.uncommitted[:_MAX_FILES]
            ]
            if count > _MAX_FILES:
                lines.append(f"- ({count - _MAX_FILES} more)")
        if project.sessions:
            lines += ["", f"Claude sessions ({len(project.sessions)}):"]
            for session in project.sessions:
                lines += _session_lines(session, prompt_chars)
    if notes:
        lines += ["", "## Notes", "", *(f"- {note}" for note in notes)]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):  # legacy Windows code pages can't print every title
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(prog="standup", description=__doc__)
    parser.add_argument(
        "period", nargs="?", default="", help="today, yesterday, week, 3d, or 2026-01-31"
    )
    parser.add_argument("--here", action="store_true", help="only the current project")
    parser.add_argument(
        "--author", action="append", default=[], metavar="EMAIL", help="another email of yours"
    )
    args = parser.parse_args(argv)
    try:
        period = period_mod.parse(args.period, datetime.now())
    except ValueError as exc:
        parser.error(str(exc))
    projects, notes = gather(period, os.getcwd(), args.here, args.author)
    print(render(period, projects, notes))
    return 0
