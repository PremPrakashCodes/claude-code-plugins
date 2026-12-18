"""Split Claude Code's session transcripts into questions and answers.

Claude Code keeps one JSONL file per session. The format is not a documented API, so
anything unexpected is skipped instead of failing the search.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

# Cheap test for the lines worth decoding; the rest is most of the file.
_WANTED_RE = re.compile(rb'"type":\s*"(?:user|assistant|ai-title|custom-title)"')
_COMMAND_RE = re.compile(r"<command-name>(.*?)</command-name>", re.S)
_ARGS_RE = re.compile(r"<command-args>(.*?)</command-args>", re.S)
# Text Claude Code adds in the user's name, such as <local-command-stdout>.
_MACHINE_RE = re.compile(
    r"\s*(?:<(?:local-command|task-notification|bash-|system-reminder)|\[Request interrupted)"
)


@dataclass
class Exchange:
    """One prompt and everything Claude wrote until the next one."""

    number: int  # position in the session, from 1
    prompt: str
    at: float  # unix seconds
    cwd: str
    uid: str = ""
    replies: list[str] = field(default_factory=list)

    @property
    def reply(self) -> str:
        return "\n\n".join(self.replies)


@dataclass
class Session:
    id: str
    title: str = ""
    cwd: str = ""  # where it started, which is where it can be resumed
    exchanges: list[Exchange] = field(default_factory=list)


def projects_dir() -> Path:
    base = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    return Path(base) / "projects"


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _str(value: Any) -> str:
    return value if isinstance(value, str) else ""


def _timestamp(value: Any) -> float:
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except (AttributeError, ValueError, OverflowError, OSError):
        return 0.0


def _text(entry: dict[str, Any]) -> str:
    content = _dict(entry.get("message")).get("content")
    if isinstance(content, list):
        blocks = [_dict(b) for b in content]
        content = "\n".join(_str(b.get("text")) for b in blocks if b.get("type") == "text")
    return _str(content).strip()


def _prompt(entry: dict[str, Any]) -> str:
    """What the user typed, or an empty string when the entry is something else."""
    if entry.get("isMeta") is True or entry.get("isCompactSummary") is True:
        return ""
    if _dict(entry.get("origin")).get("kind", "human") != "human":
        return ""
    text = _text(entry)
    command = _COMMAND_RE.search(text)
    if command:
        args = _ARGS_RE.search(text)
        return f"{command.group(1).strip()} {args.group(1).strip() if args else ''}".strip()
    return "" if _MACHINE_RE.match(text) else text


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


def _worth_keeping(exchange: Exchange) -> bool:
    if exchange.prompt.startswith("/recall"):  # an earlier search, not an answer
        return False
    # A command without a reply is housekeeping such as /clear.
    return bool(exchange.replies) or not exchange.prompt.startswith("/")


def read(path: Path) -> Session:
    session = Session(path.stem)
    ai_title = custom_title = ""
    count = 0
    for entry in _entries(path):
        kind = entry.get("type")
        if kind == "ai-title":
            ai_title = _str(entry.get("aiTitle")) or ai_title
        elif kind == "custom-title":
            custom_title = _str(entry.get("customTitle")) or custom_title
        elif kind == "user":
            cwd = _str(entry.get("cwd"))
            session.cwd = session.cwd or cwd
            prompt = _prompt(entry)
            if prompt:
                count += 1
                at, uid = _timestamp(entry.get("timestamp")), _str(entry.get("uuid"))
                session.exchanges.append(Exchange(count, prompt, at, cwd, uid))
        elif kind == "assistant" and session.exchanges:
            text = _text(entry)
            if text:
                session.exchanges[-1].replies.append(text)
    session.title = " ".join((custom_title or ai_title).split())
    session.exchanges = [e for e in session.exchanges if _worth_keeping(e)]
    return session


def _modified(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return 0.0


def load(root: Path, since: float = 0.0, skip: str = "") -> list[Session]:
    """Every session with something in it, without the one called ``skip``."""
    sessions = []
    seen: set[str] = set()  # a resumed session can repeat messages of the original
    for path in sorted(root.glob("*/*.jsonl"), key=_modified):
        if path.stem == skip or _modified(path) < since:
            continue
        session = read(path)
        fresh = [e for e in session.exchanges if e.at >= since and not (e.uid and e.uid in seen)]
        seen.update(e.uid for e in fresh)
        session.exchanges = fresh
        if fresh:
            sessions.append(session)
    return sessions


def find(root: Path, prefix: str) -> Session | None:
    """The session whose id starts with ``prefix``, if there is exactly one."""
    if not re.fullmatch(r"[0-9A-Za-z-]{4,}", prefix):
        return None
    matches = list(root.glob(f"*/{prefix}*.jsonl"))
    return read(matches[0]) if len(matches) == 1 else None
