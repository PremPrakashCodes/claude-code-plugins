"""Compose HUD segments into the final status line(s)."""

from __future__ import annotations

import os
import time
from typing import Any, Callable

from . import bars, gitinfo, transcript
from .colors import RESET, colorize, hyperlink, visible_len
from .data import HudData, Window
from .formatting import format_cost, format_duration, format_elapsed, humanize_tokens, shorten


def _threshold_color(percent: float, cfg: dict[str, Any], ok: Any, warn: Any, crit: Any) -> Any:
    """Pick a color by where ``percent`` falls against the cfg warn/crit thresholds.

    Thresholds always exist here -- config is deep-merged over DEFAULTS before
    rendering -- so this trusts ``cfg`` rather than re-declaring default values.
    """
    if percent >= cfg["critThreshold"]:
        return crit
    if percent >= cfg["warnThreshold"]:
        return warn
    return ok


def _model_name(data: HudData, cfg: dict[str, Any]) -> str:
    name = data.model_display or data.model_id or "?"
    if cfg.get("format", "short") == "short":
        name = name.split("(")[0].strip()
        prefix = "Claude "
        if name.startswith(prefix):
            name = name[len(prefix) :]
    return name


def _project_path(data: HudData, levels: int) -> str:
    path = data.cwd or ""
    segments = [s for s in path.replace("\\", "/").split("/") if s]
    if not segments:
        return "/"
    return "/".join(segments[-max(1, levels) :])


# --- individual segment renderers -----------------------------------------


def _seg_model(data, config, theme) -> str | None:
    cfg = config["model"]
    name = _model_name(data, cfg)
    text = f"[{name}]" if cfg.get("brackets", True) else name
    return colorize(text, theme["model"])


def _seg_project(data, config, theme) -> str | None:
    if not data.cwd:
        return None
    return colorize(_project_path(data, config.get("pathLevels", 1)), theme["project"])


def _seg_git(data, config, theme) -> str | None:
    cfg = config["git"]
    if not cfg.get("show", True):
        return None
    show_ahead_behind = cfg.get("showAheadBehind", True)
    show_file_stats = cfg.get("showFileStats", False)
    status = gitinfo.collect(
        data.cwd,
        ahead_behind=show_ahead_behind,
        file_stats=show_file_stats,
    )
    if not status.is_repo:
        return None

    branch = status.branch
    if cfg.get("showDirty", True) and status.dirty:
        branch += "*"
    if show_ahead_behind:
        if status.ahead:
            branch += f" ↑{status.ahead}"
        if status.behind:
            branch += f" ↓{status.behind}"
    if show_file_stats:
        stats = []
        if status.modified:
            stats.append(f"!{status.modified}")
        if status.added:
            stats.append(f"+{status.added}")
        if status.deleted:
            stats.append(f"✘{status.deleted}")
        if status.untracked:
            stats.append(f"?{status.untracked}")
        if stats:
            branch += " " + " ".join(stats)

    wrap = cfg.get("wrap") or ["git:(", ")"]  # tolerate a mis-sized/non-list value
    open_wrap, close_wrap = (list(wrap) + ["", ""])[:2]
    return (
        colorize(open_wrap, theme["gitLabel"])
        + colorize(branch, theme["gitBranch"])
        + colorize(close_wrap, theme["gitLabel"])
    )


def _context_limit(data: HudData, percent: float | None, cfg: dict[str, Any]) -> int:
    """The token limit ``percent`` is measured against, so the two agree on screen.

    Claude Code reports usage of the auto-compact window but not that window's size.
    Work it out from the tokens used, taking the roundest size that fits a
    whole-number percentage. Below 5% that is too imprecise: use the full window.
    """
    window = data.context_window
    if not window or percent is None or percent < 5 or cfg.get("percentOf") == "window":
        return window
    low = 100 * data.total_tokens / (percent + 0.5)
    high = 100 * data.total_tokens / (percent - 0.5)
    if not data.total_tokens or high >= window:  # measured against the full window
        return window
    for step in (100_000, 50_000, 10_000, 5_000):
        size = round(100 * data.total_tokens / percent / step) * step
        if low <= size <= high:
            return size
    return round(100 * data.total_tokens / percent)


def _seg_context(data, config, theme) -> str | None:
    cfg = config["context"]
    percent = data.context_percent
    if cfg.get("percentOf") == "window" and data.context_window > 0:
        percent = 100.0 * data.total_tokens / data.context_window
    # With no percentage to go by, show the token count alone rather than guess a limit.
    known = percent is not None
    color = _threshold_color(
        percent or 0, cfg, theme["contextOk"], theme["contextWarn"], theme["contextCrit"]
    )
    parts: list[str] = []

    label = cfg.get("label", "ctx")
    if label:
        parts.append(colorize(label, theme["label"]))

    if known and cfg.get("bar", True):
        parts.append(
            bars.render_bar(
                percent,
                width=cfg.get("barWidth", 10),
                style=cfg.get("barStyle", "rounded"),
                fill_color=color,
                empty_color=theme["barEmpty"],
                filled_char=config.get("customBarFilled"),
                empty_char=config.get("customBarEmpty"),
            )
        )

    value_mode = cfg.get("value", "tokens")
    limit = _context_limit(data, percent, cfg)
    value = _context_value(data, percent, limit, value_mode, color, theme)
    if value:
        parts.append(value)

    return " ".join(p for p in parts if p) or None


def _context_value(data, percent, limit, mode, color, theme) -> str:
    if mode == "none":
        return ""
    tokens = colorize(humanize_tokens(data.total_tokens), color)
    if limit:
        tokens += colorize(f"/{humanize_tokens(limit)}", theme["valueDim"])
    if percent is None:
        return tokens
    pct = colorize(f"{percent:.0f}%", color)
    if mode == "percent":
        return pct
    return f"{tokens} {pct}" if mode == "both" else tokens


def _seg_usage(data, config, theme) -> list[str]:
    cfg = config["usage"]
    labels = cfg.get("labels", {})
    now = time.time()
    cells: list[str] = []

    for window in cfg.get("windows", ["5h", "7d"]):
        info = data.windows.get(window)
        if not info or info.used_percent is None:
            continue
        percent = info.used_percent
        shown = max(0, 100 - percent) if cfg.get("value") == "remaining" else percent
        color = _threshold_color(
            percent, cfg, theme.get(window, theme["5h"]), theme["usageWarn"], theme["usageCrit"]
        )
        label = labels.get(window, window)

        piece = colorize(f"{label}:", theme["label"]) + " "
        if cfg.get("bar", False):
            piece += (
                bars.render_bar(
                    percent,
                    width=cfg.get("barWidth", 8),
                    style=cfg.get("barStyle", "rounded"),
                    fill_color=color,
                    empty_color=theme["barEmpty"],
                    filled_char=config.get("customBarFilled"),
                    empty_char=config.get("customBarEmpty"),
                )
                + " "
            )
        piece += colorize(f"{shown:.0f}%", color)

        if cfg.get("showPace"):
            projected = _projected_percent(window, info, now)
            if projected is not None and projected >= 90:
                role = "usageCrit" if projected > 100 else "usageWarn"
                piece += " " + colorize(f"→{min(projected, 999):.0f}%", theme[role])

        if cfg.get("showSpendAmount") and info.used_usd is not None and info.limit_usd is not None:
            amount = f"{format_cost(info.used_usd)}/{format_cost(info.limit_usd)}"
            piece += " " + colorize(amount, theme["valueDim"])

        if cfg.get("showReset", True) and info.resets_at:
            reset = _format_reset(info.resets_at, now, cfg.get("resetFormat", "relative"))
            if reset:
                piece += " " + colorize(f"({reset})", theme["label"])
        cells.append(piece)
    return cells


_WINDOW_SECONDS = {"5h": 5 * 3600, "7d": 7 * 86400}


def _projected_percent(window: str, info: Window, now: float) -> float | None:
    """Where usage ends up at the reset if it continues at the window's average rate.

    None when that can't be told: no reset time, an unknown window length, or usage
    below 10%, where a projection is mostly noise.
    """
    length = _WINDOW_SECONDS.get(window)
    if not length or not info.resets_at or info.used_percent is None or info.used_percent < 10:
        return None
    elapsed = length - (info.resets_at - now)
    return info.used_percent * length / elapsed if 0 < elapsed < length else None


def _format_reset(resets_at: float, now: float, mode: str) -> str:
    if resets_at <= now:  # already elapsed -> show nothing, in either mode
        return ""
    if mode == "absolute":
        return time.strftime("%H:%M", time.localtime(resets_at))
    return format_duration(resets_at - now)


def _seg_cost(data, config, theme) -> str | None:
    if data.cost_usd is None:
        return None
    return colorize(format_cost(data.cost_usd, config["cost"].get("label", "$")), theme["cost"])


def _seg_session(data, config, theme) -> list[str]:
    cfg = config["session"]
    cells: list[str] = []
    if cfg.get("showDuration") and data.duration_ms:
        cells.append(colorize(format_duration(data.duration_ms / 1000), theme["session"]))
    if cfg.get("showLines") and (data.lines_added or data.lines_removed):
        added = colorize(f"+{data.lines_added or 0}", theme["linesAdded"])
        removed = colorize(f"-{data.lines_removed or 0}", theme["linesRemoved"])
        cells.append(f"{added} {removed}")
    return cells


def _seg_effort(data, config, theme) -> str | None:
    parts = [data.effort, "fast" if data.fast_mode else ""]
    return colorize(" ".join(p for p in parts if p), theme["info"]) or None


def _seg_cache(data, config, theme) -> str | None:
    if data.cache_hit_ratio is None:
        return None
    expires = data.cache_expires_at
    warm = data.cache_warm and (expires is None or expires > time.time())
    text = f"{data.cache_hit_ratio * 100:.0f}%" + ("" if warm else " cold")
    value = colorize(text, theme["contextOk"] if warm else theme["contextWarn"])
    label = config["cache"].get("label", "cache")
    return colorize(f"{label}:", theme["label"]) + " " + value if label else value


def _seg_pr(data, config, theme) -> str | None:
    if data.pr_number is None:
        return None
    cfg = config["pr"]
    name = f"MR !{data.pr_number}" if data.pr_is_mr else f"PR #{data.pr_number}"
    text = colorize(name, theme["info"])
    if cfg.get("link", True):
        text = hyperlink(text, data.pr_url)
    if cfg.get("showState", True) and data.pr_state:
        role = {
            "approved": "contextOk",
            "pending": "contextWarn",
            "changes_requested": "contextCrit",
        }.get(data.pr_state, "valueDim")
        text += " " + colorize(data.pr_state.replace("_", " "), theme[role])
    return text


def _activity(data: HudData) -> transcript.Activity:
    if data.activity is None:
        data.activity = transcript.read(data.transcript_path)
    return data.activity


def _limit(cfg: dict[str, Any], key: str) -> int:
    value = cfg.get(key)
    return value if isinstance(value, int) and value > 0 else 0


def _tool_name(name: str) -> str:
    return name.rsplit("__", 1)[-1] if name.startswith("mcp__") else name


def _seg_tools(data, config, theme) -> list[str]:
    cfg = config["tools"]
    hidden = cfg.get("hide") or []
    activity = _activity(data)
    cells: list[str] = []
    running = [t for t in activity.running.values() if t.name not in hidden]
    for tool in running[-2:]:
        cell = (
            colorize("◐", theme["contextWarn"])
            + " "
            + colorize(_tool_name(tool.name), theme["info"])
        )
        if cfg.get("showTarget", True) and tool.target:
            cell += colorize(f": {shorten(tool.target, 24)}", theme["label"])
        cells.append(cell)
    done = [(name, n) for name, n in activity.done.most_common() if name not in hidden]
    for name, count in done[: _limit(cfg, "maxDone")]:
        cells.append(
            colorize("✓", theme["contextOk"])
            + f" {colorize(_tool_name(name), theme['info'])} "
            + colorize(f"×{count}", theme["label"])
        )
    return cells


# A finished agent stays visible this long. One "running" for hours was most likely
# lost with the session that started it.
_AGENT_DONE_SECONDS = 60
_AGENT_STALE_SECONDS = 6 * 3600


def _seg_agents(data, config, theme) -> list[str]:
    cfg = config["agents"]
    now = time.time()
    agents = list(_activity(data).agents.values())
    running = [
        a
        for a in agents
        if a.ended is None and (a.started is None or now - a.started < _AGENT_STALE_SECONDS)
    ]
    recent = [a for a in agents if a.ended is not None and now - a.ended < _AGENT_DONE_SECONDS]
    cells: list[str] = []
    for agent in (running[::-1] + recent[::-1])[: _limit(cfg, "max")]:
        icon, role = ("◐", "contextWarn") if agent.ended is None else ("✓", "contextOk")
        cell = colorize(icon, theme[role]) + " " + colorize(shorten(agent.kind, 24), theme["info"])
        if cfg.get("showDescription", True) and agent.description:
            cell += colorize(f": {shorten(agent.description, 40)}", theme["label"])
        if agent.started is not None:
            end = now if agent.ended is None else agent.ended
            cell += colorize(f" ({format_elapsed(end - agent.started)})", theme["label"])
        cells.append(cell)
    return cells


def _seg_todos(data, config, theme) -> str | None:
    todos = list(_activity(data).todos.values())
    if not todos:
        return None
    done = sum(t.status == "completed" for t in todos)
    progress = colorize(f"({done}/{len(todos)})", theme["label"])
    if done == len(todos):
        return colorize("✓ todos", theme["contextOk"]) + " " + progress
    # The task in progress, or else the next one up.
    current = next((t for t in todos if t.status == "in_progress"), None)
    current = current or next(t for t in todos if t.status == "pending")
    text = shorten(current.text, _limit(config["todos"], "maxWidth") or 40)
    return f"{colorize('▸', theme['contextWarn'])} {colorize(text, theme['info'])} {progress}"


def _info_segment(attr: str, prefix: str = "") -> Callable:
    """A segment that shows one text field of HudData, or nothing when it is empty."""

    def seg(data, config, theme) -> str | None:
        value = getattr(data, attr)
        if not value:
            return None
        label = colorize(prefix, theme["label"]) + " " if prefix else ""
        return label + colorize(value, theme["info"])

    return seg


# Renderers may return a str, a list[str], or None.
_RENDERERS: dict[str, Callable] = {
    "model": _seg_model,
    "project": _seg_project,
    "git": _seg_git,
    "context": _seg_context,
    "usage": _seg_usage,
    "cost": _seg_cost,
    "session": _seg_session,
    "effort": _seg_effort,
    "cache": _seg_cache,
    "pr": _seg_pr,
    "agent": _info_segment("agent", "agent:"),
    "worktree": _info_segment("worktree", "wt:"),
    "vim": _info_segment("vim_mode"),
    "name": _info_segment("session_name"),
    "tools": _seg_tools,
    "agents": _seg_agents,
    "todos": _seg_todos,
}


def _collect_rows(data: HudData, config: dict[str, Any], theme: dict[str, Any]) -> list[list[str]]:
    """Rendered cells per row; a "newline" entry in ``segments`` starts a new row."""
    rows: list[list[str]] = [[]]
    for name in config.get("segments", []):
        if name == "newline":
            rows.append([])
            continue
        cells = rows[-1]
        renderer = _RENDERERS.get(name)
        if not renderer:
            continue
        try:
            result = renderer(data, config, theme)
        except Exception:  # a single bad segment must never break the line
            continue
        if not result:
            continue
        if isinstance(result, list):
            cells.extend(c for c in result if c)
        else:
            cells.append(result)
    return [row for row in rows if row]


# An empty-looking row. The escapes and no-break space keep it from being trimmed
# away as a blank line.
_BLANK_ROW = f"{RESET}\N{NO-BREAK SPACE}{RESET}"


def _gap(config: dict[str, Any], key: str) -> str:
    """The 0-3 blank rows set by ``config[key]``, each ending in a newline."""
    count = config.get(key, 0)
    return f"{_BLANK_ROW}\n" * min(max(count, 0), 3) if isinstance(count, int) else ""


def render(data: HudData, config: dict[str, Any], theme: dict[str, Any]) -> str:
    rows = _collect_rows(data, config, theme)
    if not rows:
        return ""
    separator = colorize(config.get("separator", " | "), theme["separator"])

    # Sets the HUD apart from Claude Code's own footer ("auto mode on", ...).
    bottom = ("\n" + _gap(config, "bottomGap")).rstrip("\n")

    if config.get("layout") == "expanded":
        return "\n".join(cell for row in rows for cell in row) + bottom

    margin = config.get("widthMargin", 4)
    joiner = "\n" + _gap(config, "rowGap")
    return joiner.join(_truncate(row, separator, margin) for row in rows) + bottom


def _columns() -> int:
    """Best-effort terminal width: COLUMNS env, then /dev/tty, else 0 (unknown).

    Status-line stdout is a pipe (Claude Code captures it), so we query the
    controlling terminal directly via /dev/tty rather than stdout. The fd is
    opened non-blocking so this never hangs when there is no controlling
    terminal (e.g. headless or under a test harness).
    """
    try:
        env = int(os.environ.get("COLUMNS", "0"))
        if env > 0:
            return env
    except ValueError:
        pass
    fd = None
    try:
        fd = os.open("/dev/tty", os.O_RDONLY | os.O_NONBLOCK)
        return os.get_terminal_size(fd).columns
    except (AttributeError, OSError, ValueError):  # Windows has no O_NONBLOCK
        return 0
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass


def _truncate(cells: list[str], separator: str, margin: int = 0) -> str:
    """Drop trailing cells if the joined line overflows the terminal width.

    ``margin`` columns are kept free for the spacing Claude Code adds around the
    line; without it, Claude Code cuts the end off with an ellipsis.

    Operates on the cell list, not the joined string, so a cell whose text
    happens to contain the (colored) separator's escape bytes can't corrupt the
    cell boundaries.
    """
    columns = _columns()
    cells = list(cells)
    if columns <= 0:  # unknown width
        return separator.join(cells)
    columns = max(1, columns - margin)
    while len(cells) > 1 and visible_len(separator.join(cells)) > columns:
        cells.pop()
    return separator.join(cells)
