"""Turn a hook's input into an alert, or decide that none is needed."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DONE, NEEDS_YOU, FAILED = "done", "needs_you", "failed"

_TITLES = {
    DONE: "Claude finished",
    NEEDS_YOU: "Claude needs you",
    FAILED: "Claude stopped on an error",
}

# With one of these still running, Claude has only paused and will continue by itself.
# Shells don't count: a dev server may run all day.
_RESUMING_TASKS = ("subagent", "workflow")

_STALE_SECONDS = 7 * 86400
_ENDED = " ended"


@dataclass
class Alert:
    kind: str
    project: str = ""
    summary: str = ""  # safe to send anywhere
    details: str = ""  # may quote the conversation

    @property
    def title(self) -> str:
        return _TITLES[self.kind] + (f" · {self.project}" if self.project else "")

    def body(self, with_details: bool) -> str:
        return (self.details if with_details else "") or self.summary


def format_duration(seconds: float) -> str:
    minutes, secs = divmod(int(max(0, seconds)), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}h {minutes}m"
    return f"{minutes}m {secs}s" if minutes else f"{secs}s"


def first_line(value: Any, width: int = 160) -> str:
    """The first line with text in it, without Markdown markers or control characters."""
    for line in value.splitlines() if isinstance(value, str) else []:
        line = re.sub(r"[\x00-\x1f\x7f-\x9f]|[*`]+|^\s*(#+|>|-)\s+", "", line).strip()
        if line:
            return line if len(line) <= width else line[: width - 1].rstrip() + "…"
    return ""


class Turns:
    """Remembers when each session's current turn began, in one small file per session.

    Prompts can arrive during a turn, from the user or from a background agent that reports
    back. They must not restart the clock, so a turn lasts until ``end``.
    """

    def __init__(self, data_dir: str) -> None:
        self._dir = Path(data_dir) / "turns" if data_dir else None

    def _file(self, session: Any) -> Path | None:
        name = re.sub(r"[^A-Za-z0-9_-]", "", session) if isinstance(session, str) else ""
        return self._dir / name if self._dir and name else None

    def start(self, session: Any, now: float) -> None:
        path = self._file(session)
        if not path:
            return
        elapsed = self.elapsed(session, now)
        if elapsed is not None and elapsed < _STALE_SECONDS and not self._ended(path):
            return
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(str(now), encoding="utf-8")
            for old in path.parent.iterdir():
                if now - old.stat().st_mtime > _STALE_SECONDS:
                    old.unlink()
        except OSError:
            pass

    def end(self, session: Any) -> None:
        """The next prompt starts a new turn. The start stays, in case Claude goes on after all."""
        path = self._file(session)
        try:
            if path and path.exists() and not self._ended(path):
                with path.open("a", encoding="utf-8") as file:
                    file.write(_ENDED)
        except OSError:
            pass

    @staticmethod
    def _ended(path: Path) -> bool:
        try:
            return path.read_text(encoding="utf-8").endswith(_ENDED)
        except (OSError, ValueError):
            return True

    def elapsed(self, session: Any, now: float) -> float | None:
        path = self._file(session)
        try:
            return (
                max(0.0, now - float(path.read_text(encoding="utf-8").split()[0])) if path else None
            )
        except (IndexError, OSError, ValueError):
            return None


def _will_resume(payload: dict[str, Any]) -> bool:
    tasks = payload.get("background_tasks")
    return isinstance(tasks, list) and any(
        isinstance(t, dict) and t.get("type") in _RESUMING_TASKS for t in tasks
    )


def to_alert(
    payload: dict[str, Any], turns: Turns, min_seconds: float, now: float | None = None
) -> Alert | None:
    now = time.time() if now is None else now
    event = payload.get("hook_event_name")
    session = payload.get("session_id")
    cwd = payload.get("cwd")
    project = re.split(r"[\\/]", cwd.rstrip("\\/"))[-1] if isinstance(cwd, str) else ""

    if event == "UserPromptSubmit":
        turns.start(session, now)
        return None
    if event == "Notification":
        message = first_line(payload.get("message"))
        return Alert(NEEDS_YOU, project, "Waiting for your answer", message)
    if event == "Interrupt":
        turns.end(session)
        return None
    if event == "StopFailure":
        turns.end(session)
        error = payload.get("error")
        reason = error.replace("_", " ") if isinstance(error, str) else "unknown"
        message = first_line(payload.get("last_assistant_message"))
        return Alert(FAILED, project, f"Error: {reason}", message)
    if event == "Stop":
        if _will_resume(payload):
            return None
        turns.end(session)
        elapsed = turns.elapsed(session, now)
        # With no start time, alert: a spare alert is better than a missed one.
        if elapsed is not None and elapsed < min_seconds:
            return None
        worked = f"Worked for {format_duration(elapsed)}" if elapsed is not None else "Done"
        return Alert(DONE, project, worked, first_line(payload.get("last_assistant_message")))
    return None
