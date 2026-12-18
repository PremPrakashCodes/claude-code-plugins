"""Read live activity (tools, agents, todos) from the session transcript.

Claude Code appends every message to a JSONL file and passes its path on stdin.
The format is not a documented API, so anything unexpected is skipped: a missing
or changed field hides an entry instead of breaking the line.
"""

from __future__ import annotations

import json
import os
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

# Only the end of a longer transcript is read, to keep each refresh fast.
_MAX_BYTES = 16 * 1024 * 1024

# Cheap test for the lines worth decoding; the rest is most of the file.
_WANTED_RE = re.compile(rb'"tool_use"|"type":\s*"user"|<task-id>')
_TASK_ID_RE = re.compile(r"<task-id>([^<]+)</task-id>")
_TOOL_USE_ID_RE = re.compile(r"<tool-use-id>([^<]+)</tool-use-id>")

_AGENT_TOOLS = ("Agent", "Task")
_STATUSES = ("pending", "in_progress", "completed")


@dataclass
class Tool:
    name: str
    target: str = ""


@dataclass
class Agent:
    kind: str
    description: str = ""
    started: float | None = None  # unix seconds
    ended: float | None = None
    launched: bool = False  # runs in the background; its tool result is only the launch


@dataclass
class Todo:
    text: str
    status: str = "pending"


@dataclass
class Activity:
    """Tools of the current turn, and the session's agents and todos."""

    running: dict[str, Tool] = field(default_factory=dict)  # by tool_use id
    done: Counter = field(default_factory=Counter)  # finished calls by tool name
    agents: dict[str, Agent] = field(default_factory=dict)  # by tool_use id
    todos: dict[str, Todo] = field(default_factory=dict)  # by task id


def _text(value: Any) -> str:
    return " ".join(value.split()) if isinstance(value, str) else ""


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _timestamp(value: Any) -> float | None:
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except (AttributeError, ValueError, OverflowError, OSError):
        return None


def _target(name: str, args: dict[str, Any]) -> str:
    if name in ("Read", "Edit", "Write", "NotebookEdit"):
        path = _text(args.get("file_path") or args.get("notebook_path"))
        return path.replace("\\", "/").rsplit("/", 1)[-1]
    if name in ("Grep", "Glob"):
        return _text(args.get("pattern"))
    if name == "Bash":
        return _text(args.get("command"))
    if name == "Skill":
        return _text(args.get("skill"))
    return ""


class _Parser:
    def __init__(self) -> None:
        self.activity = Activity()
        self._task_ids: dict[str, str] = {}  # background task id -> Agent tool_use id
        self._stops: dict[str, str] = {}  # TaskStop tool_use id -> task id
        self._created = 0

    def entry(self, entry: dict[str, Any]) -> None:
        if entry.get("isSidechain") is True:  # a subagent's own messages
            return
        kind = entry.get("type")
        at = _timestamp(entry.get("timestamp"))
        content = _dict(entry.get("message")).get("content")
        self._notice(entry, kind, content, at)
        # Other entry types can replay earlier messages, so only real turns count.
        if kind not in ("assistant", "user"):
            return
        blocks = [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []
        if kind == "user" and self._is_prompt(entry, content, blocks):
            self._new_turn()
        for block in blocks:
            if block.get("type") == "tool_use":
                self._tool_use(block, at)
            elif block.get("type") == "tool_result":
                self._tool_result(block, _dict(entry.get("toolUseResult")), at)

    @staticmethod
    def _is_prompt(entry: dict[str, Any], content: Any, blocks: list[dict[str, Any]]) -> bool:
        if entry.get("isMeta") is True or entry.get("isCompactSummary") is True:
            return False
        if _dict(entry.get("origin")).get("kind") == "task-notification":
            return False
        if isinstance(content, str):
            return not content.lstrip().startswith("<task-notification>")
        return bool(blocks) and all(b.get("type") != "tool_result" for b in blocks)

    def _new_turn(self) -> None:
        a = self.activity
        a.running.clear()
        a.done.clear()
        # An agent with no result by now was interrupted, unless it is in the background.
        a.agents = {k: v for k, v in a.agents.items() if v.launched or v.ended is not None}
        if all(todo.status == "completed" for todo in a.todos.values()):
            a.todos.clear()

    def _notice(self, entry: dict[str, Any], kind: Any, content: Any, at: float | None) -> None:
        """A background agent's end is announced in a notification, not a tool result."""
        if kind == "queue-operation":
            text = entry.get("content") if entry.get("operation") == "enqueue" else None
        elif kind == "attachment":
            text = _dict(entry.get("attachment")).get("prompt")
        elif kind == "user" and _dict(entry.get("origin")).get("kind") == "task-notification":
            text = content
        else:
            return
        if not isinstance(text, str):
            return
        task = _TASK_ID_RE.search(text)
        if not task:
            return
        use = _TOOL_USE_ID_RE.search(text)
        self._end_agent(use.group(1) if use else self._task_ids.get(task.group(1), ""), at)

    def _end_agent(self, use_id: str, at: float | None) -> None:
        agent = self.activity.agents.get(use_id)
        if agent and agent.ended is None:
            agent.ended = at if at is not None else 0.0

    def _tool_use(self, block: dict[str, Any], at: float | None) -> None:
        use_id, name = block.get("id"), block.get("name")
        if not isinstance(use_id, str) or not isinstance(name, str):
            return
        args = _dict(block.get("input"))
        a = self.activity
        if name in _AGENT_TOOLS:
            kind = _text(args.get("subagent_type")) or "agent"
            a.agents[use_id] = Agent(kind, _text(args.get("description")), at)
        elif name == "TodoWrite":
            todos = args.get("todos")
            items = [_dict(t) for t in todos] if isinstance(todos, list) else []
            a.todos = {
                f"todo-{i}": Todo(_text(t.get("content")), t["status"])
                for i, t in enumerate(items)
                if t.get("status") in _STATUSES
            }
        elif name == "TaskCreate":
            # Tasks are numbered from 1; the result confirms the number.
            self._created += 1
            a.todos[str(self._created)] = Todo(_text(args.get("subject")))
            self._task_ids[use_id] = str(self._created)
        elif name == "TaskUpdate":
            self._update_todo(args)
        else:
            if name == "TaskStop" and isinstance(args.get("task_id"), str):
                self._stops[use_id] = args["task_id"]
            a.running[use_id] = Tool(name, _target(name, args))

    def _update_todo(self, args: dict[str, Any]) -> None:
        todos = self.activity.todos
        key = str(args.get("taskId"))
        if args.get("status") == "deleted":
            todos.pop(key, None)
        elif key in todos:
            if args.get("status") in _STATUSES:
                todos[key].status = args["status"]
            todos[key].text = _text(args.get("subject")) or todos[key].text

    def _tool_result(self, block: dict[str, Any], result: dict[str, Any], at: float | None) -> None:
        use_id = block.get("tool_use_id")
        if not isinstance(use_id, str):
            return
        a = self.activity
        failed = block.get("is_error") is True
        tool = a.running.pop(use_id, None)
        if tool:
            a.done[tool.name] += 1
        if use_id in self._stops:
            stopped = self._stops.pop(use_id)
            if not failed:
                self._end_agent(self._task_ids.get(stopped, ""), at)
        elif use_id in a.agents:
            if isinstance(result.get("agentId"), str):
                self._task_ids[result["agentId"]] = use_id
            if not failed and (
                result.get("isAsync") is True or result.get("status") == "async_launched"
            ):
                a.agents[use_id].launched = True
            else:
                self._end_agent(use_id, at)
        elif use_id in self._task_ids:
            self._confirm_todo(self._task_ids.pop(use_id), result, failed)

    def _confirm_todo(self, guess: str, result: dict[str, Any], failed: bool) -> None:
        todos = self.activity.todos
        number = str(_dict(result.get("task")).get("id") or guess)
        if failed:
            todos.pop(guess, None)
            self._created -= 1
        elif number != guess and guess in todos:
            # The start of a long transcript was not read: continue from the real number.
            todos[number] = todos.pop(guess)
            if number.isdigit():
                self._created = int(number)


def read(path: str, max_bytes: int = _MAX_BYTES) -> Activity:
    """The activity recorded in the transcript at ``path``; empty if it can't be read."""
    parser = _Parser()
    if not path or not os.path.isfile(path):
        return parser.activity
    try:
        with open(path, "rb") as f:
            skip = os.fstat(f.fileno()).st_size - max_bytes
            if skip > 0:
                f.seek(skip)
                f.readline()  # drop the partial line
            for line in f:
                if not _WANTED_RE.search(line):
                    continue
                try:
                    entry = json.loads(line)
                except (RecursionError, ValueError):  # e.g. a line still being written
                    continue
                if isinstance(entry, dict):
                    parser.entry(entry)
    except OSError:
        pass
    return parser.activity
