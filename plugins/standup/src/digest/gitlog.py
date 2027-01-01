"""Read the user's own commits and unfinished changes from git.

Best-effort: a folder that is gone, is not a repository, or is slow is skipped.
"""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass, field

from .period import Period

_TIMEOUT = 10


@dataclass
class Repo:
    root: str
    branch: str = ""
    commits: list[str] = field(default_factory=list)  # subjects, oldest first
    uncommitted: list[str] = field(default_factory=list)  # changed files now, newest first
    changed_at: list[float] = field(default_factory=list)  # when those files last changed
    problem: str = ""


def _run(args: list[str], cwd: str) -> str | None:
    try:
        result = subprocess.run(
            # No optional locks: never make the user's own git command fail.
            ["git", "--no-optional-locks", "-C", cwd, *args],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            encoding="utf-8",
            errors="replace",
            timeout=_TIMEOUT,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout if result.returncode == 0 else None


def locate(folder: str) -> tuple[str, str] | None:
    """The repository's shared git folder, equal for all its worktrees, and its root."""
    if not os.path.isdir(folder):
        return None
    out = _run(["rev-parse", "--git-common-dir", "--show-toplevel"], folder)
    lines = out.splitlines() if out else []
    if len(lines) != 2:
        return None
    return os.path.realpath(os.path.join(folder, lines[0])), lines[1]


def _commits(repo: Repo, period: Period, authors: set[str]) -> None:
    if _run(["rev-parse", "--verify", "-q", "HEAD"], repo.root) is None:
        return  # no commits yet
    since = f"--since=@{int(period.start.timestamp())}"
    out = _run(
        ["log", "--branches", "HEAD", "--no-merges", since, "--format=%at%x1f%ae%x1f%s"],
        repo.root,
    )
    if out is None:
        repo.problem = "could not read commits"
        return
    found = set()  # a rebased copy on another branch has the same time and subject
    for line in out.split("\n"):
        parts = line.split("\x1f", 2)
        if len(parts) != 3 or not parts[0].isdigit():
            continue
        at, email, subject = int(parts[0]), parts[1].lower(), parts[2].strip()
        if email in authors and period.contains(at):
            found.add((at, subject))
    repo.commits = [subject for _, subject in sorted(found)]


def _uncommitted(repo: Repo) -> None:
    out = _run(["status", "--porcelain", "-z"], repo.root)
    entries = iter(out.split("\0") if out else [])
    found = []
    for entry in entries:
        if len(entry) < 4:
            continue
        state, path = entry[:2], entry[3:]
        if "R" in state or "C" in state:
            next(entries, None)  # the old name follows
        try:
            changed = os.lstat(os.path.join(repo.root, path)).st_mtime
        except OSError:
            changed = 0.0  # deleted, so the time is unknown
        found.append((changed, path))
    found.sort(key=lambda item: (-item[0], item[1]))
    repo.uncommitted = [path for _, path in found]
    repo.changed_at = [changed for changed, _ in found if changed]


def collect(root: str, period: Period, extra_authors: list[str]) -> Repo:
    repo = Repo(root)
    repo.branch = (_run(["symbolic-ref", "--short", "-q", "HEAD"], root) or "").strip()
    email = (_run(["config", "user.email"], root) or "").strip()
    authors = {a.strip().lower() for a in [email, *extra_authors] if a.strip()}
    if authors:
        _commits(repo, period, authors)
    else:
        repo.problem = "no commits read, because git user.email is not set"
    _uncommitted(repo)
    return repo
