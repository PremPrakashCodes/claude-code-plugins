"""Deliver an alert. Each sender raises an exception when it fails."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable
from urllib.parse import unquote, urlsplit

from . import macos
from .config import Config
from .events import DONE, FAILED, NEEDS_YOU, Alert

_TIMEOUT = 10
_MAX_RESPONSE = 1_000_000
_ICON = Path(__file__).resolve().parents[2] / ".claude-plugin" / "icon.png"


class DeliveryError(Exception):
    """A failure whose message is safe to show: it never contains a URL or token."""


def _run(args: list[str], **env: str) -> None:
    try:
        subprocess.run(
            args,
            check=True,
            timeout=_TIMEOUT,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env={**os.environ, **env},
        )
    except FileNotFoundError:
        raise DeliveryError(f"{args[0]} is not installed") from None
    except subprocess.TimeoutExpired:
        raise DeliveryError(f"{args[0]} timed out") from None
    except (OSError, subprocess.SubprocessError):
        raise DeliveryError(f"{args[0]} failed") from None


# The text is passed as arguments or environment variables, never as part of a script,
# so nothing Claude writes can run as code.
_APPLESCRIPT = (
    "on run argv",
    "display notification (item 2 of argv) with title (item 1 of argv)",
    "end run",
)
_POWERSHELL = """
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$n = New-Object System.Windows.Forms.NotifyIcon
$n.Icon = [System.Drawing.SystemIcons]::Information
$n.Visible = $true
$n.ShowBalloonTip(5000, $env:NOTIFY_TITLE, $env:NOTIFY_BODY, 'Info')
Start-Sleep -Seconds 5
$n.Dispose()
"""


def send_desktop(alert: Alert, config: Config) -> None:
    title, body = alert.title, alert.body(with_details=True)
    if sys.platform == "darwin":
        try:
            macos.send(title, body, _run)
        except Exception:  # still notify, but as Script Editor
            script = [part for line in _APPLESCRIPT for part in ("-e", line)]
            _run(["osascript", *script, title, body])
    elif sys.platform == "win32":
        _run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", _POWERSHELL],
            NOTIFY_TITLE=title,
            NOTIFY_BODY=body,
        )
    else:
        _run(["notify-send", "--app-name=Claude Code", f"--icon={_ICON}", "--", title, body])


_MAC_SOUNDS = {DONE: "Glass", NEEDS_YOU: "Ping", FAILED: "Basso"}
_LINUX_SOUNDS = {DONE: "complete", NEEDS_YOU: "message", FAILED: "dialog-error"}
_WINDOWS_SOUNDS = {DONE: "SystemAsterisk", NEEDS_YOU: "SystemExclamation", FAILED: "SystemHand"}


def send_sound(alert: Alert, config: Config) -> None:
    if sys.platform == "darwin":
        _run(["afplay", f"/System/Library/Sounds/{_MAC_SOUNDS[alert.kind]}.aiff"])
    elif sys.platform == "win32":
        import winsound

        try:
            winsound.PlaySound(_WINDOWS_SOUNDS[alert.kind], winsound.SND_ALIAS)
        except RuntimeError:
            raise DeliveryError("Windows could not play the sound") from None
    elif shutil.which("canberra-gtk-play"):
        _run(["canberra-gtk-play", "-i", _LINUX_SOUNDS[alert.kind]])
    else:
        name = _LINUX_SOUNDS[alert.kind]
        _run(["paplay", f"/usr/share/sounds/freedesktop/stereo/{name}.oga"])


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect would resend the token to another address, so treat it as an error."""

    # Stop before urllib parses the new address: a malformed one would raise an error
    # that leaves the response open.
    def http_error_302(self, *args: Any, **kwargs: Any) -> None:
        return None

    http_error_301 = http_error_303 = http_error_307 = http_error_308 = http_error_302


def _request(url: str, data: dict[str, Any] | None = None, **headers: str) -> bytes:
    """POST ``data`` as JSON, or GET when there is none. Returns the response body."""
    try:
        request = urllib.request.Request(
            url,
            data=None if data is None else json.dumps(data).encode("utf-8"),
            headers={"Content-Type": "application/json", **headers},
        )
        with urllib.request.build_opener(_NoRedirect).open(request, timeout=_TIMEOUT) as response:
            return response.read(_MAX_RESPONSE)
    except urllib.error.HTTPError as exc:
        exc.close()  # the error is also the open response
        raise DeliveryError(f"the server answered HTTP {exc.code}") from None
    except OSError:  # includes URLError and timeouts
        raise DeliveryError("could not reach the server") from None
    except Exception:  # e.g. a malformed URL, whose message would quote it
        raise DeliveryError("the request could not be sent; check the URL") from None


def send_slack(alert: Alert, config: Config) -> None:
    if not config.slack_webhook.startswith("https://"):
        raise DeliveryError("the webhook URL must start with https://")
    text = f"{alert.title}\n{alert.body(config.share_details)}"
    for char, escaped in (("&", "&amp;"), ("<", "&lt;"), (">", "&gt;")):
        text = text.replace(char, escaped)  # also stops <!channel> mentions
    _request(config.slack_webhook, {"text": text})


_NTFY_TAGS = {DONE: "white_check_mark", NEEDS_YOU: "raised_hand", FAILED: "warning"}


def send_phone(alert: Alert, config: Config) -> None:
    try:
        url = urlsplit(config.ntfy_url)
    except ValueError:
        url = urlsplit("")
    base, _, topic = url.path.rstrip("/").rpartition("/")
    if url.scheme not in ("https", "http") or not url.netloc or not topic:
        raise DeliveryError("the ntfy URL must look like https://ntfy.sh/your-topic")
    data = {
        "topic": unquote(topic),
        "title": alert.title,
        "message": alert.body(config.share_details),
        "tags": [_NTFY_TAGS[alert.kind]],
        "priority": 3 if alert.kind == DONE else 4,
    }
    token = config.ntfy_token
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    _request(f"{url.scheme}://{url.netloc}{base}/", data, **headers)


def _telegram(config: Config, method: str, data: dict[str, Any] | None = None) -> bytes:
    # The token becomes part of the URL, so make sure it is only a token.
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", config.telegram_token):
        raise DeliveryError("the bot token must look like 123456:ABC...")
    return _request(f"https://api.telegram.org/bot{config.telegram_token}/{method}", data)


def send_telegram(alert: Alert, config: Config) -> None:
    if not config.telegram_chat_id:
        raise DeliveryError("the chat ID is not set; run /notify:setup telegram to find it")
    data = {
        "chat_id": config.telegram_chat_id,
        "text": f"{alert.title}\n{alert.body(config.share_details)}",
        "link_preview_options": {"is_disabled": True},
    }
    _telegram(config, "sendMessage", data)


def telegram_chats(config: Config) -> dict[str, str]:
    """Chats that recently wrote to the bot: chat ID -> a name to recognize it by."""
    chats: dict[str, str] = {}
    try:
        updates = json.loads(_telegram(config, "getUpdates"))["result"]
        for update in updates:
            for event in update.values():
                chat = event.get("chat") if isinstance(event, dict) else None
                if not isinstance(chat, dict) or not isinstance(chat.get("id"), int):
                    continue
                parts = [chat.get("title"), chat.get("first_name"), chat.get("last_name")]
                name = " ".join(p for p in parts if isinstance(p, str))
                # Anyone can write to a bot and pick their name, so keep only plain text.
                name = re.sub(r"[^\w .'-]", "", name)[:40].strip() or "no name"
                kind = "private" if chat.get("type") == "private" else "group"
                chats[str(chat["id"])] = f"{name}, {kind}"
    except (AttributeError, KeyError, TypeError, ValueError):
        raise DeliveryError("Telegram sent an unexpected answer") from None
    return dict(list(chats.items())[-5:])


def send_teams(alert: Alert, config: Config) -> None:
    if not config.teams_webhook.startswith("https://"):
        raise DeliveryError("the webhook URL must start with https://")

    def line(text: str, **style: Any) -> dict[str, Any]:
        # Text runs show text as it is; a TextBlock would treat it as Markdown.
        run = {"type": "TextRun", "text": text, **style}
        return {"type": "RichTextBlock", "inlines": [run]}

    card = {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "type": "AdaptiveCard",
        "version": "1.4",
        "body": [line(alert.title, weight="Bolder"), line(alert.body(config.share_details))],
    }
    attachment = {
        "contentType": "application/vnd.microsoft.card.adaptive",
        "contentUrl": None,
        "content": card,
    }
    _request(config.teams_webhook, {"type": "message", "attachments": [attachment]})


def enabled(config: Config) -> dict[str, Callable[[Alert, Config], None]]:
    channels = {
        "desktop": (config.desktop, send_desktop),
        "sound": (config.sound, send_sound),
        "slack": (config.slack_webhook, send_slack),
        "phone": (config.ntfy_url, send_phone),
        "telegram": (config.telegram_token, send_telegram),
        "teams": (config.teams_webhook, send_teams),
    }
    return {name: send for name, (on, send) in channels.items() if on}


def deliver(alert: Alert, config: Config) -> dict[str, str]:
    """Send to every enabled channel at once; returns an error, or "", per channel."""

    def attempt(send: Callable[[Alert, Config], None]) -> str:
        try:
            send(alert, config)
        except DeliveryError as exc:
            return str(exc)
        except Exception as exc:
            return type(exc).__name__  # its message could contain a secret
        return ""

    channels = enabled(config)
    with ThreadPoolExecutor(max_workers=6) as pool:
        return dict(zip(channels, pool.map(attempt, channels.values())))
