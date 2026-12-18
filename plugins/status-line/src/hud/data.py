"""Parse the JSON payload Claude Code pipes to the status line on stdin.

Only the fields the HUD needs are extracted, each behind a tolerant getter so a
missing or renamed field degrades gracefully instead of crashing the line.
"""

from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass, field
from typing import Any

from .transcript import Activity


@dataclass
class Window:
    """A rate-limit window (5-hour, 7-day, or gateway spend limit)."""

    used_percent: float | None = None
    resets_at: float | None = None  # unix seconds
    used_usd: float | None = None  # spend limit only
    limit_usd: float | None = None  # spend limit only


@dataclass
class HudData:
    session_id: str = ""
    transcript_path: str = ""
    model_display: str = ""
    model_id: str = ""
    cwd: str = ""
    context_window: int = 0  # size comes from the payload; 0 = not reported
    total_tokens: int = 0
    context_percent: float | None = None  # None = unknown
    cost_usd: float | None = None
    duration_ms: float | None = None
    lines_added: int | None = None
    lines_removed: int | None = None
    windows: dict[str, Window] = field(default_factory=dict)
    session_name: str = ""
    effort: str = ""
    fast_mode: bool = False
    agent: str = ""
    worktree: str = ""
    vim_mode: str = ""
    pr_number: int | None = None
    pr_url: str = ""
    pr_state: str = ""
    pr_is_mr: bool = False  # GitLab merge request
    cache_hit_ratio: float | None = None  # 0-1
    cache_warm: bool = False
    cache_expires_at: float | None = None  # unix seconds
    activity: Activity | None = None  # read from transcript_path when a segment needs it


def _get(d: Any, *path: str, default: Any = None) -> Any:
    cur = d
    for key in path:
        if not isinstance(cur, dict):
            return default
        cur = cur.get(key)
    return cur if cur is not None else default


def _num(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        # json.loads accepts NaN/Infinity; keep them out so int()/formatting
        # downstream never raises or renders "inf%".
        result = float(value)
        return result if math.isfinite(result) else None
    return None


def _str(value: Any) -> str:
    return value if isinstance(value, str) else ""


def parse(stdin_json: dict[str, Any]) -> HudData:
    d = stdin_json or {}
    data = HudData()

    session_id = d.get("session_id")
    data.session_id = session_id if isinstance(session_id, str) else ""
    data.transcript_path = _str(d.get("transcript_path"))
    data.model_display = _get(d, "model", "display_name", default="") or ""
    data.model_id = _get(d, "model", "id", default="") or ""

    data.cwd = _get(d, "workspace", "current_dir") or d.get("cwd") or ""

    window_size = _num(_get(d, "context_window", "context_window_size"))
    data.context_window = int(window_size) if window_size and window_size > 0 else 0

    usage = _get(d, "context_window", "current_usage")
    usage = usage if isinstance(usage, dict) else {}
    data.total_tokens = int(
        (_num(usage.get("input_tokens")) or 0)
        + (_num(usage.get("cache_creation_input_tokens")) or 0)
        + (_num(usage.get("cache_read_input_tokens")) or 0)
    )

    native_used = _num(_get(d, "context_window", "used_percentage"))
    if native_used is not None and native_used >= 0:  # trust an explicit 0
        data.context_percent = native_used
    elif data.context_window > 0:
        data.context_percent = 100.0 * data.total_tokens / data.context_window

    data.cost_usd = _num(_get(d, "cost", "total_cost_usd"))
    data.duration_ms = _num(_get(d, "cost", "total_duration_ms"))
    la = _num(_get(d, "cost", "total_lines_added"))
    lr = _num(_get(d, "cost", "total_lines_removed"))
    data.lines_added = int(la) if la is not None else None
    data.lines_removed = int(lr) if lr is not None else None

    mapping = {"5h": "five_hour", "7d": "seven_day", "spend": "spend_limit"}
    for key, source in mapping.items():
        block = _get(d, "rate_limits", source)
        if isinstance(block, dict) and block:
            data.windows[key] = Window(
                used_percent=_num(block.get("used_percentage")),
                resets_at=_num(block.get("resets_at")),
                used_usd=_num(block.get("used_usd")),
                limit_usd=_num(block.get("limit_usd")),
            )

    data.session_name = _str(d.get("session_name"))
    data.effort = _str(_get(d, "effort", "level"))
    data.fast_mode = d.get("fast_mode") is True
    data.agent = _str(_get(d, "agent", "name"))
    # worktree.* covers Claude worktree sessions; workspace.git_worktree any linked one.
    data.worktree = _str(_get(d, "worktree", "name")) or _str(_get(d, "workspace", "git_worktree"))
    data.vim_mode = _str(_get(d, "vim", "mode"))

    number = _num(_get(d, "pr", "number"))
    data.pr_number = int(number) if number is not None else None
    data.pr_url = _str(_get(d, "pr", "url"))
    data.pr_state = _str(_get(d, "pr", "review_state"))
    data.pr_is_mr = _get(d, "pr", "kind") == "mr"

    data.cache_hit_ratio = _num(_get(d, "prompt_cache", "hit_ratio"))
    data.cache_warm = _get(d, "prompt_cache", "warm") is True
    data.cache_expires_at = _num(_get(d, "prompt_cache", "expires_at"))
    if _get(d, "prompt_cache", "caching_observed") is False:
        data.cache_hit_ratio = None  # caching is off or unreported: nothing to show
    return data


def read_payload() -> dict[str, Any]:
    """Read and JSON-decode the stdin payload, tolerating empty/malformed input."""
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
    except (RecursionError, ValueError):
        payload = {}
    return payload if isinstance(payload, dict) else {}
