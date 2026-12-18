"""macOS notifications with the plugin's own name and icon.

macOS shows the icon of the app that sends a notification, and there is no way to pass
another one. So the first notification builds a tiny AppleScript app in the plugin's
data directory, and that app sends them. Without it they would come from Script Editor.
"""

from __future__ import annotations

import os
import plistlib
import shutil
import tempfile
from pathlib import Path
from typing import Callable

_NAME = "Claude Code Notify.app"
# Raise this when the app's script, icon or settings change, so it is built again.
_BUILD = "1"
_ICON = Path(__file__).resolve().parents[2] / "assets" / "icon.icns"

# The text arrives in environment variables, so it can't run as code. They are missing
# when the user clicks a notification, which opens the app again: it then just quits.
_SCRIPT = """
on run
    try
        set theTitle to do shell script "printenv NOTIFY_TITLE"
        set theBody to do shell script "printenv NOTIFY_BODY"
    on error
        return
    end try
    display notification theBody with title theTitle
    delay 1
end run
"""


def _build(app: Path, run: Callable[[list[str]], None]) -> None:
    app.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=str(app.parent)) as tmp:
        new = Path(tmp) / _NAME
        run(["osacompile", "-o", str(new), "-e", _SCRIPT])
        resources = new / "Contents" / "Resources"
        shutil.copyfile(str(_ICON), str(resources / "applet.icns"))
        info_path = new / "Contents" / "Info.plist"
        info = plistlib.loads(info_path.read_bytes())
        # The default icon is also in an asset catalog, which would win over ours.
        info.pop("CFBundleIconName", None)
        if (resources / "Assets.car").exists():
            (resources / "Assets.car").unlink()
        # Keep only what a notification needs: no Dock icon, no privacy prompts.
        info = {k: v for k, v in info.items() if not k.endswith("UsageDescription")}
        info["CFBundleIdentifier"] = "com.premprakashcodes.claude-code-notify"
        info["LSUIElement"] = True
        info_path.write_bytes(plistlib.dumps(info))
        run(["codesign", "--force", "--sign", "-", str(new)])
        try:
            new.rename(app)
        except OSError:
            if not app.exists():  # otherwise another session has just built it
                raise


def send(title: str, body: str, run: Callable[[list[str]], None]) -> None:
    """Notify through the app. Raises if it can't be built or opened."""
    data_dir = os.environ.get("CLAUDE_PLUGIN_DATA")
    if not data_dir:
        raise OSError("no data directory")
    app = Path(data_dir) / "macos" / _BUILD / _NAME
    if not app.exists():
        _build(app, run)
    text = ["--env", f"NOTIFY_TITLE={title}", "--env", f"NOTIFY_BODY={body}"]
    # -n: a new instance for each notification; -g: don't take the focus.
    run(["open", "-n", "-g", *text, str(app)])
