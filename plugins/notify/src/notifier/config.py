"""Plugin options, which Claude Code exports as CLAUDE_PLUGIN_OPTION_<KEY>."""

from __future__ import annotations

import math
import os
from dataclasses import dataclass, field
from typing import Mapping


@dataclass
class Config:
    desktop: bool = True
    sound: bool = True
    # Secrets: kept out of repr so they can't end up in a log or traceback.
    slack_webhook: str = field(default="", repr=False)
    ntfy_url: str = field(default="", repr=False)
    ntfy_token: str = field(default="", repr=False)
    telegram_token: str = field(default="", repr=False)
    telegram_chat_id: str = ""
    teams_webhook: str = field(default="", repr=False)
    min_seconds: float = 30
    share_details: bool = False


def load(env: Mapping[str, str] | None = None) -> Config:
    """Read the options; a missing or invalid value keeps its default."""
    env = os.environ if env is None else env

    def text(key: str) -> str:
        return env.get(f"CLAUDE_PLUGIN_OPTION_{key.upper()}", "").strip()

    def flag(key: str, default: bool) -> bool:
        value = text(key).lower()
        return value in ("true", "1", "yes", "on") if value else default

    try:
        seconds = float(text("min_seconds"))
    except ValueError:
        seconds = math.nan
    return Config(
        desktop=flag("desktop", Config.desktop),
        sound=flag("sound", Config.sound),
        slack_webhook=text("slack_webhook"),
        ntfy_url=text("ntfy_url"),
        ntfy_token=text("ntfy_token"),
        telegram_token=text("telegram_token"),
        telegram_chat_id=text("telegram_chat_id"),
        teams_webhook=text("teams_webhook"),
        min_seconds=seconds if math.isfinite(seconds) else Config.min_seconds,
        share_details=flag("share_details", Config.share_details),
    )
