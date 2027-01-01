"""Configuration: defaults, named themes, presets, and loading/merging.

User config lives at ``$CLAUDE_CONFIG_DIR/plugins/status-line/config.json``
(``~/.claude/...`` by default). It is deep-merged over ``DEFAULTS`` so a partial
file only overrides the keys it sets. A ``"theme"`` selects a base color set;
anything under ``"colors"`` overrides individual roles on top of the theme.
"""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Defaults
# ---------------------------------------------------------------------------

DEFAULTS: dict[str, Any] = {
    "layout": "compact",  # "compact" | "expanded" (one segment per line)
    "rowGap": 0,  # blank rows (0-3) between rows split by "newline"
    "bottomGap": 0,  # blank rows (0-3) below the HUD, above Claude Code's footer
    "separator": " | ",  # joins segments; rendered in the "separator" color
    "theme": "default",
    "pathLevels": 1,  # directory levels shown for the project segment
    # Columns kept free: Claude Code pads the line by 4. Add 2x statusLine.padding.
    "widthMargin": 4,
    # Segment order. Remove an entry to hide it. Known: model, project, git,
    # context, usage, cost, session, effort, cache, pr, agent, worktree, vim, name,
    # tools, agents, todos.
    # Add "newline" between entries to continue on the next row.
    "segments": ["model", "project", "git", "context", "usage"],
    "model": {
        "format": "short",  # "short" -> "Opus 4.8" | "full" -> raw display name
        "brackets": True,
    },
    "context": {
        "label": "ctx",
        "value": "tokens",  # "tokens" (86k/1.0M) | "percent" | "both" | "none"
        # What the bar, percentage and token limit measure: "autocompact" -> the
        # point where Claude Code compacts | "window" -> the full context window
        "percentOf": "autocompact",
        "bar": True,
        "barStyle": "rounded",  # any name from bars.available_styles()
        "barWidth": 10,
        "warnThreshold": 70,
        "critThreshold": 85,
    },
    "usage": {
        "windows": ["5h", "7d", "spend"],  # "spend" needs a Claude apps gateway
        "showSpendAmount": False,  # "$314.12/$500.00" after the spend percentage
        "labels": {"5h": "5h", "7d": "7d", "spend": "spend"},  # rename here, e.g. {"7d": "weekly"}
        "value": "percent",  # "percent" | "remaining"
        "bar": False,
        "barStyle": "rounded",
        "barWidth": 8,
        "showReset": True,  # the "(2h 17m)" countdown
        "resetFormat": "relative",  # "relative" | "absolute"
        "showPace": False,  # "→130%" when the current rate ends at 90% or more by the reset
        "warnThreshold": 75,
        "critThreshold": 90,
    },
    "git": {
        "show": True,
        "showDirty": True,
        "showAheadBehind": True,
        "showFileStats": False,
        "wrap": ["git:(", ")"],  # text around the branch
    },
    "cost": {
        "label": "$",
    },
    "session": {
        "showDuration": False,
        "showLines": False,  # +added/-removed
    },
    "cache": {
        "label": "cache",  # prompt-cache hit ratio
    },
    "pr": {
        "showState": True,  # approved / pending / changes requested / draft
        "link": True,  # clickable in terminals with OSC 8 support
    },
    # tools, agents and todos read the session transcript.
    "tools": {
        "showTarget": True,  # the file, pattern or command of a running tool
        "maxDone": 4,  # finished tools to count ("✓ Read ×3"); 0 hides them
        "hide": ["Poll"],  # tool names to leave out
    },
    "agents": {
        "max": 3,  # running agents, then those that finished in the last minute
        "showDescription": True,
    },
    "todos": {
        "maxWidth": 40,  # characters of the current todo to show
    },
    # Per-role color overrides applied on top of the active theme.
    "colors": {},
    # Optional explicit bar glyphs; when set they override the style's glyphs.
    # Named customBar* to avoid colliding with the "barEmpty" theme *color* role.
    "customBarFilled": None,
    "customBarEmpty": None,
}

# ---------------------------------------------------------------------------
# Themes -- role -> color spec (see colors.py for spec syntax)
# ---------------------------------------------------------------------------

_BASE_ROLES: dict[str, Any] = {
    "model": "cyan",
    "project": "yellow+underline",
    "gitLabel": "magenta",
    "gitBranch": "cyan",
    "label": "dim",
    "separator": "dim",
    "value": "green",
    "valueDim": "dim",
    "barEmpty": "gray",
    "contextOk": "green",
    "contextWarn": "yellow",
    "contextCrit": "red",
    "cost": "green",
    "session": "dim",
    "linesAdded": "green",
    "linesRemoved": "red",
    # per-window usage colors; <window>Warn/<window>Crit escalate.
    "5h": "brightBlue",
    "7d": "brightMagenta",
    "spend": "brightCyan",
    "info": "cyan",  # effort, pr, agent, worktree, vim, name, tools, agents, todos
    "usageWarn": "brightMagenta",
    "usageCrit": "red",
}

THEMES: dict[str, dict[str, Any]] = {
    "default": _BASE_ROLES,
    "nord": {
        **_BASE_ROLES,
        "model": "#88c0d0",
        "project": "#ebcb8b",
        "gitBranch": "#8fbcbb",
        "gitLabel": "#b48ead",
        "contextOk": "#a3be8c",
        "contextWarn": "#ebcb8b",
        "contextCrit": "#bf616a",
        "value": "#a3be8c",
        "5h": "#81a1c1",
        "7d": "#b48ead",
        "spend": "#8fbcbb",
        "info": "#88c0d0",
        "usageWarn": "#d08770",
        "usageCrit": "#bf616a",
        "barEmpty": "#4c566a",
    },
    "dracula": {
        **_BASE_ROLES,
        "model": "#8be9fd",
        "project": "#f1fa8c",
        "gitBranch": "#50fa7b",
        "gitLabel": "#ff79c6",
        "contextOk": "#50fa7b",
        "contextWarn": "#f1fa8c",
        "contextCrit": "#ff5555",
        "value": "#50fa7b",
        "5h": "#bd93f9",
        "7d": "#ff79c6",
        "spend": "#8be9fd",
        "info": "#8be9fd",
        "usageWarn": "#ffb86c",
        "usageCrit": "#ff5555",
        "barEmpty": "#44475a",
    },
    "gruvbox": {
        **_BASE_ROLES,
        "model": "#83a598",
        "project": "#fabd2f",
        "gitBranch": "#8ec07c",
        "gitLabel": "#d3869b",
        "contextOk": "#b8bb26",
        "contextWarn": "#fabd2f",
        "contextCrit": "#fb4934",
        "value": "#b8bb26",
        "5h": "#83a598",
        "7d": "#d3869b",
        "spend": "#8ec07c",
        "info": "#83a598",
        "usageWarn": "#fe8019",
        "usageCrit": "#fb4934",
        "barEmpty": "#504945",
    },
    "mono": {
        **_BASE_ROLES,
        "model": "white",
        "project": "white+underline",
        "gitBranch": "white",
        "gitLabel": "dim",
        "contextOk": "white",
        "contextWarn": "white",
        "contextCrit": "bold",
        "value": "white",
        "5h": "white",
        "7d": "white",
        "spend": "white",
        "info": "white",
        "usageWarn": "white",
        "usageCrit": "bold",
        "barEmpty": "dim",
    },
}

# ---------------------------------------------------------------------------
# Presets -- partial configs applied over DEFAULTS by /configure
# ---------------------------------------------------------------------------

PRESETS: dict[str, dict[str, Any]] = {
    "minimal": {
        "segments": ["model", "context"],
        "context": {"value": "percent"},
    },
    "essential": {
        "segments": ["model", "project", "git", "context", "usage"],
    },
    "full": {
        "segments": [
            "model",
            "effort",
            "project",
            "git",
            "pr",
            "agent",
            "worktree",
            "newline",
            "context",
            "usage",
            "cache",
            "cost",
            "session",
            "newline",
            "todos",
            "agents",
            "tools",
        ],
        "context": {"value": "both"},
        "usage": {"showPace": True},
        "session": {"showDuration": True, "showLines": True},
        "git": {"showFileStats": True},
    },
}


# ---------------------------------------------------------------------------
# Loading / merging
# ---------------------------------------------------------------------------


def config_path() -> Path:
    base = os.environ.get("CLAUDE_CONFIG_DIR") or str(Path.home() / ".claude")
    return Path(base) / "plugins" / "status-line" / "config.json"


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


def load(path: Path | None = None) -> dict[str, Any]:
    """Return the effective config (defaults deep-merged with the user file)."""
    target = path or config_path()
    user: dict[str, Any] = {}
    try:
        if target.exists():
            user = json.loads(target.read_text(encoding="utf-8-sig"))
    except (OSError, RecursionError, ValueError):  # ValueError: not JSON, or not UTF-8
        user = {}
    if not isinstance(user, dict):
        user = {}
    return _deep_merge(DEFAULTS, user)


def resolve_theme(config: dict[str, Any]) -> dict[str, Any]:
    """Merge the named theme with per-role ``colors`` overrides."""
    theme = THEMES.get(config.get("theme", "default"), THEMES["default"])
    overrides = config.get("colors")
    if not isinstance(overrides, dict):  # a non-dict "colors" must not crash {**...}
        overrides = {}
    return {**theme, **overrides}
