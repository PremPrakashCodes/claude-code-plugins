"""Run one hook event: read it from stdin, then send the alert it calls for.

Always exits quietly. A failed alert must never disturb the Claude Code session, so
failures only go to notify.log in the plugin's data directory.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

from . import channels, events
from . import config as config_mod

_MAX_LOG_BYTES = 100_000


def _read_payload() -> dict[str, Any]:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
    except (RecursionError, ValueError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _log(data_dir: str, results: dict[str, str]) -> None:
    failed = [f"{name}: {error}" for name, error in results.items() if error]
    if not failed or not data_dir:
        return
    path = Path(data_dir) / "notify.log"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        full = path.exists() and path.stat().st_size > _MAX_LOG_BYTES
        with path.open("w" if full else "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {'; '.join(failed)}\n")
    except OSError:
        pass


_CHANNELS = ("desktop", "sound", "slack", "teams", "telegram", "phone")


def _tell_claude(lines: list[str]) -> None:
    output = {"hookEventName": "UserPromptExpansion", "additionalContext": "\n".join(lines)}
    print(json.dumps({"hookSpecificOutput": output}))


def _test(config: config_mod.Config) -> dict[str, str]:
    """Send a test alert and hand the results to Claude, for /notify:test."""
    alert = events.Alert(events.DONE, "test", "Alerts are working")
    results = channels.deliver(alert, config)
    lines = ["notify test results:"]
    for name in _CHANNELS:
        if name not in results:
            lines.append(f"- {name}: off")
        else:
            lines.append(f"- {name}: " + (f"failed, {results[name]}" if results[name] else "sent"))
    _tell_claude(lines)
    return results


def _setup(config: config_mod.Config) -> None:
    """Hand the current settings to Claude, without any secret, for /notify:setup."""
    on = channels.enabled(config)
    lines = ["notify current settings:"]
    lines += [f"- {name}: {'on' if name in on else 'off'}" for name in _CHANNELS]
    lines.append(f"- min_seconds: {config.min_seconds:g}")
    lines.append(f"- share_details: {'on' if config.share_details else 'off'}")
    if config.telegram_token:
        lines.append(f"- telegram_chat_id: {config.telegram_chat_id or 'not set'}")
        try:
            chats = channels.telegram_chats(config)
            lines.append("Telegram chats that wrote to the bot recently:")
            lines += [f"- {chat_id} ({name})" for chat_id, name in chats.items()] or ["- none"]
        except channels.DeliveryError as exc:
            lines.append(f"Looking up Telegram chats failed: {exc}")
    _tell_claude(lines)


def main() -> None:
    try:
        payload = _read_payload()
        config = config_mod.load()
        data_dir = os.environ.get("CLAUDE_PLUGIN_DATA", "")
        if payload.get("hook_event_name") == "UserPromptExpansion":
            if payload.get("command_name") == "notify:setup":
                _setup(config)
            else:
                _log(data_dir, _test(config))
            return
        alert = events.to_alert(payload, events.Turns(data_dir), config.min_seconds)
        if alert:
            _log(data_dir, channels.deliver(alert, config))
    except Exception:
        pass
