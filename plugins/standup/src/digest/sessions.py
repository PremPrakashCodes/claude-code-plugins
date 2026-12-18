"""Read what the user worked on from Claude Code's session transcripts.

Claude Code keeps one JSONL file per session. The format is not a documented API, so
anything unexpected is skipped instead of failing the report.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from .period import Period

# Cheap test for the lines worth decoding; the rest is most of the file.
_WANTED_RE = re.compile(rb'"type":\s*"(?:user|assistant|ai-title|custom-title)"')
_COMMAND_RE = re.compile(r"<command-name>(.*?)</command-name>", re.S)
_ARGS_RE = re.compile(r"<command-args>(.*?)</command-args>", re.S)
# Text Claude Code adds in the user's name, such as <local-command-stdout>.
_MACHINE_RE = re.compile(
    r"<(?:local-command|task-notification|bash-|system-reminder)|\[Request interrupted"
)
_IMAGE_RE = re.compile(r"\[Image #\d+\]")

# Scratch folders hold experiments and automated runs, not projects.
_TEMP_DIRS = tuple({os.path.realpath(d) for d in (tempfile.gettempdir(), "/tmp")})


@dataclass
class Session:
    title: str = ""
    cwd: str = ""
    branch: str = ""
    started: float = 0.0  # unix seconds of the first prompt in the period
    prompts: list[str] = field(default_factory=list)
    reply: str = ""  # Claude's last message in the period
    folders: set[str] = field(default_factory=set)


def projects_dir() -> Path:
    base = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    return Path(base) / "projects"


def _is_temp(path: str) -> bool:
    real = os.path.realpath(path)
    return any(real == d or real.startswith(d + os.sep) for d in _TEMP_DIRS)


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _str(value: Any) -> str:
    return value if isinstance(value, str) else ""


def _timestamp(value: Any) -> float | None:
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except (AttributeError, ValueError, OverflowError, OSError):
        return None


def _text(content: Any) -> str:
    """The text of a message, on one line."""
    if isinstance(content, list):
        blocks = [_dict(b) for b in content]
        content = " ".join(_str(b.get("text")) for b in blocks if b.get("type") == "text")
    return " ".join(_str(content).split())


def _prompt(entry: dict[str, Any]) -> str:
    """What the user typed, or an empty string when the entry is something else."""
    if entry.get("isMeta") is True or entry.get("isCompactSummary") is True:
        return ""
    if _dict(entry.get("origin")).get("kind", "human") != "human":
        return ""
    text = _text(_dict(entry.get("message")).get("content"))
    command = _COMMAND_RE.search(text)
    if command:
        args = _ARGS_RE.search(text)
        name, rest = command.group(1).strip(), args.group(1).strip() if args else ""
        # Without arguments it is housekeeping such as /clear.
        return f"{name} {rest}" if rest and not name.startswith("/standup") else ""
    if _MACHINE_RE.match(text) or not _IMAGE_RE.sub("", text).strip():
        return ""
    return text


def _entries(path: Path):
    try:
        with path.open("rb") as f:
            for line in f:
                if not _WANTED_RE.search(line):
                    continue
                try:
                    entry = json.loads(line.decode("utf-8", "replace"))
                except (RecursionError, ValueError):
                    continue
                if isinstance(entry, dict) and entry.get("isSidechain") is not True:
                    yield entry
    except OSError:
        return


def read(path: Path, period: Period, seen: set[str]) -> Session | None:
    """The part of a session inside the period, or None when the user typed nothing then.

    ``seen`` holds message ids from other files, since a resumed session can repeat them.
    """
    session = Session()
    ai_title = custom_title = ""
    for entry in _entries(path):
        kind = entry.get("type")
        if kind == "ai-title":
            ai_title = _text(entry.get("aiTitle")) or ai_title
        elif kind == "custom-title":
            custom_title = _text(entry.get("customTitle")) or custom_title
        at = _timestamp(entry.get("timestamp"))
        if at is None or not period.contains(at):
            continue
        if kind == "user":
            prompt, uid = _prompt(entry), _str(entry.get("uuid"))
            if not prompt or (uid and uid in seen):
                continue
            seen.add(uid)
            cwd = _str(entry.get("cwd"))
            if not session.prompts:
                session.started, session.cwd = at, cwd
            session.prompts.append(prompt)
            session.branch = _str(entry.get("gitBranch")) or session.branch
            if cwd:
                session.folders.add(cwd)
        elif kind == "assistant" and session.prompts:
            session.reply = _text(_dict(entry.get("message")).get("content")) or session.reply
    if not session.prompts or not session.cwd or _is_temp(session.cwd):
        return None
    session.title = custom_title or ai_title
    if session.branch == "HEAD":  # detached, or not a repository
        session.branch = ""
    return session


def _modified(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return 0.0


def collect(root: Path, period: Period) -> list[Session]:
    files = sorted(root.glob("*/*.jsonl"), key=_modified)
    seen: set[str] = set()
    start = period.start.timestamp()
    found = [read(f, period, seen) for f in files if _modified(f) >= start]
    return sorted((s for s in found if s), key=lambda s: s.started)


def known_folders(root: Path) -> set[str]:
    """One folder per project Claude Code has been used in, whenever that was."""
    newest: dict[Path, Path] = {}
    for path in sorted(root.glob("*/*.jsonl"), key=_modified):
        newest[path.parent] = path
    folders = set()
    for path in newest.values():
        cwd = next((c for c in (_str(e.get("cwd")) for e in _entries(path)) if c), "")
        if cwd and not _is_temp(cwd):
            folders.add(cwd)
    return folders
