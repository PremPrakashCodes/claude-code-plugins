"""Storage that only the tool itself can clean safely. Reports it with the tool's own command."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

_NO_DOCKER = "did not answer. Start it and scan again to see what it uses."


def folders() -> list[tuple[str, Path, str]]:
    """Name, folder, and command for each tool that stored something."""
    home = Path.home()
    mac = sys.platform == "darwin"
    data = home / "Library" if mac else home / ".local" / "share"
    found = [
        ("uv cache", home / ".cache" / "uv", "uv cache prune"),
        ("pnpm store", data / "pnpm" / "store", "pnpm store prune"),
        ("Go modules", home / "go" / "pkg" / "mod", "go clean -modcache"),
    ]
    if mac:
        simulators = home / "Library" / "Developer" / "CoreSimulator" / "Devices"
        found += [
            (
                "Homebrew downloads and old versions",
                home / "Library/Caches/Homebrew",
                "brew cleanup",
            ),
            ("iOS simulators", simulators, "xcrun simctl delete unavailable"),
        ]
    return [tool for tool in found if tool[1].is_dir()]


def docker() -> list[str]:
    """What Docker says it uses and can free, or nothing if it isn't installed."""
    if not shutil.which("docker"):
        return []
    try:
        result = subprocess.run(
            ["docker", "system", "df", "--format", "{{.Type}}: {{.Size}}, unused {{.Reclaimable}}"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            encoding="utf-8",
            errors="replace",
            timeout=20,
            env={**os.environ, "DOCKER_CLI_HINTS": "false"},
        )
    except (OSError, subprocess.SubprocessError):
        return [_NO_DOCKER]
    return result.stdout.splitlines() if result.returncode == 0 else [_NO_DOCKER]
