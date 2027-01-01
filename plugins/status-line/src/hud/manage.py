"""The setup and configuration steps behind /status-line:setup and /status-line:configure.

Each step is one self-contained command. Claude runs every shell command in a fresh shell,
so nothing may depend on a variable from an earlier step.
"""

from __future__ import annotations

import argparse
import copy
import datetime
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from . import bars, cli, colors, render
from . import config as config_mod

_CHOICES = {
    "layout": ["compact", "expanded"],
    "theme": list(config_mod.THEMES),
    "model.format": ["short", "full"],
    "context.value": ["tokens", "percent", "both", "none"],
    "context.percentOf": ["autocompact", "window"],
    "context.barStyle": bars.available_styles(),
    "usage.value": ["percent", "remaining"],
    "usage.barStyle": bars.available_styles(),
    "usage.resetFormat": ["relative", "absolute"],
}
_ITEMS = {
    "segments": [*render._RENDERERS, "newline"],
    "usage.windows": ["5h", "7d", "spend"],
}
# Objects whose keys are up to the user.
_OPEN = ("colors", "usage.labels")
_STATUSLINE_OPTIONS = {"refreshInterval": int, "padding": int, "hideVimModeIndicator": bool}


def _settings_path() -> Path:
    return config_mod.config_path().parent.parent.parent / "settings.json"


def _command_path() -> Path:
    """Where the installer leaves the command that Claude Code should run."""
    return config_mod.config_path().with_name("command.txt")


def _read(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        text = path.read_text(encoding="utf-8-sig")
        data = json.loads(text) if text.strip() else {}
    except ValueError as exc:
        raise SystemExit(f"{path} is not valid JSON, so it was left alone: {exc}") from exc
    if not isinstance(data, dict):
        raise SystemExit(f"{path} must contain a JSON object, so it was left alone.")
    return data


def _write(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("saved:", path)


def _write_settings(data: dict[str, Any]) -> None:
    path = _settings_path()
    if path.exists():
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        backup = path.with_name(f"{path.name}.bak.{stamp}")
        shutil.copy(path, backup)
        print("backup:", backup)
    _write(path, data)


def _status_line(settings: dict[str, Any]) -> dict[str, Any]:
    status = settings.get("statusLine")
    return dict(status) if isinstance(status, dict) else {}


# --- Config keys ------------------------------------------------------------


def _default(key: str) -> Any:
    value: Any = config_mod.DEFAULTS
    for part in key.split("."):
        if not isinstance(value, dict) or part not in value:
            raise SystemExit(f"unknown option: {key}")
        value = value[part]
    return value


def _value(key: str, text: str) -> Any:
    """The value for ``key``, checked, because the HUD silently ignores a wrong one."""
    try:
        value = json.loads(text)
    except ValueError:
        value = text
    group, _, name = key.rpartition(".")
    if group == "colors":
        _check_color(name, value)
    if group in _OPEN:
        return value if group == "colors" else text
    default = _default(key)
    if isinstance(default, dict):
        raise SystemExit(f"{key} is a group; set one of its options, such as {key}.NAME=VALUE")
    if isinstance(default, str) or default is None:
        value = None if default is None and value is None else str(text)
    elif isinstance(default, bool):
        if not isinstance(value, bool):
            raise SystemExit(f"{key} must be true or false")
    elif isinstance(default, int):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise SystemExit(f"{key} must be a number")
    elif isinstance(default, list):
        if not isinstance(value, list):
            value = [item.strip() for item in text.split(",") if item.strip()]
    if key in _CHOICES and value not in _CHOICES[key]:
        raise SystemExit(f"{key} must be one of: {', '.join(_CHOICES[key])}")
    unknown = [str(item) for item in value if item not in _ITEMS[key]] if key in _ITEMS else []
    if unknown:
        raise SystemExit(f"{key} can't contain {', '.join(unknown)}; use: {', '.join(_ITEMS[key])}")
    return value


def _check_color(role: str, value: Any) -> None:
    roles = config_mod.THEMES["default"]
    if role not in roles:
        raise SystemExit(f"unknown color role: {role}; use: {', '.join(roles)}")
    if not colors.is_valid(value):
        raise SystemExit(
            f"colors.{role} can't be {value!r}; use a number from 0 to 255, #rrggbb, or names "
            f"joined with +: {', '.join([*colors._NAMED, *colors._STYLES])}"
        )


def _assign(config: dict[str, Any], pairs: list[str]) -> dict[str, Any]:
    result = copy.deepcopy(config)
    for pair in pairs:
        key, equals, text = pair.partition("=")
        if not equals:
            raise SystemExit(f"expected KEY=VALUE, not {pair!r}")
        value = _value(key, text)
        target = result
        *groups, last = key.split(".")
        for group in groups:
            if not isinstance(target.get(group), dict):
                target[group] = {}
            target = target[group]
        target[last] = value
    return result


def _drop(config: dict[str, Any], path: tuple[str, ...]) -> None:
    """Remove a key, and its group if that leaves the group empty."""
    group = config.get(path[0])
    if len(path) == 1:
        config.pop(path[0], None)
    elif isinstance(group, dict):
        _drop(group, path[1:])
        if not group:
            del config[path[0]]


def _leaves(value: dict[str, Any], prefix: tuple[str, ...] = ()) -> list[tuple[str, ...]]:
    paths = []
    for key, child in value.items():
        path = (*prefix, key)
        paths += _leaves(child, path) if isinstance(child, dict) else [path]
    return paths


# --- Steps ------------------------------------------------------------------


def status() -> None:
    config = config_mod.config_path()
    command = _status_line(_read(_settings_path())).get("command")
    print("config:", config, "" if config.exists() else "(not created yet)")
    print("settings:", _settings_path())
    print("current statusLine command:", command or "none")


def wire(replace: bool) -> None:
    """Point Claude Code's statusLine at the installed HUD."""
    path = _command_path()
    command = path.read_text(encoding="utf-8-sig").strip() if path.exists() else ""
    if not command:
        raise SystemExit("The HUD is not installed yet. Run the install step first.")
    settings = _read(_settings_path())
    status = _status_line(settings)
    old = status.get("command")
    if old and old != command and "status-line" not in old and not replace:
        raise SystemExit(f"Another status line is set: {old}\nTo replace it, add --replace.")
    _check(command)
    if old and old != command:
        previous = path.with_name("previous-statusline.txt")
        previous.write_text(old + "\n", encoding="utf-8")
        print("previous command:", previous)
    # Keep the user's other statusLine options (padding, hideVimModeIndicator, ...).
    status.update({"type": "command", "command": command})
    # Updates are event-driven; a timer keeps reset countdowns current while idle.
    status.setdefault("refreshInterval", 60)
    settings["statusLine"] = status
    _write_settings(settings)


def _check(command: str) -> None:
    """Stop before settings.json changes if the command prints nothing."""
    payload = json.dumps(cli._demo_payload())
    try:
        done = subprocess.run(
            command,
            # Claude Code uses Git Bash or PowerShell on Windows, never cmd.exe. What the
            # installer writes there is a plain program with arguments, which needs no shell.
            shell=os.name != "nt",
            input=payload.encode(),
            stdout=subprocess.PIPE,
            timeout=30,
        )
    except OSError as exc:
        raise SystemExit(f"This command did not run, so nothing changed: {command}\n{exc}") from exc
    except subprocess.TimeoutExpired:
        raise SystemExit(f"This command did not finish, so nothing changed: {command}") from None
    if done.returncode or not done.stdout.strip():
        raise SystemExit(f"This command printed no status line, so nothing changed: {command}")


def preset(name: str, if_missing: bool) -> None:
    """Replace the options that presets control, and keep all others."""
    path = config_mod.config_path()
    if if_missing and path.exists():
        print("config exists, left unchanged:", path)
        return
    config = _read(path)
    for values in config_mod.PRESETS.values():
        for leaf in _leaves(values):
            _drop(config, leaf)
    # "minimal" used to turn git off this way, which would hide it in the other presets too.
    _drop(config, ("git", "show"))
    _write(path, config_mod._deep_merge(config, config_mod.PRESETS[name]))


def set_options(pairs: list[str]) -> None:
    path = config_mod.config_path()
    _write(path, _assign(_read(path), pairs))


def unset_options(keys: list[str]) -> None:
    path = config_mod.config_path()
    config = _read(path)
    for key in keys:
        if key.rpartition(".")[0] not in _OPEN:
            _default(key)
        _drop(config, tuple(key.split(".")))
    _write(path, config)


def statusline(pairs: list[str]) -> None:
    """Change options that Claude Code itself reads, next to the command."""
    settings = _read(_settings_path())
    status = _status_line(settings)
    if not status.get("command"):
        raise SystemExit("No status line is set up yet. Run /status-line:setup first.")
    for pair in pairs:
        key, _, text = pair.partition("=")
        kind = _STATUSLINE_OPTIONS.get(key)
        if not kind:
            raise SystemExit(f"{key} must be one of: {', '.join(_STATUSLINE_OPTIONS)}")
        try:
            value = json.loads(text)
        except ValueError:
            value = None
        if type(value) is not kind or value < 0:
            raise SystemExit(f"{key} must be {'true or false' if kind is bool else 'a number'}")
        status[key] = value
    settings["statusLine"] = status
    _write_settings(settings)


def preview(pairs: list[str]) -> None:
    """Render sample data with the saved config, plus options to try without saving."""
    config = _assign(_read(config_mod.config_path()), pairs)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "config.json"
        path.write_text(json.dumps(config), encoding="utf-8")
        cli.main(["--demo", "--config", str(path)])


def main(argv: list[str] | None = None) -> None:
    cli._use_utf8()
    parser = argparse.ArgumentParser(prog="hud.sh", description="Set up and configure the HUD.")
    commands = parser.add_subparsers(dest="step", metavar="STEP")
    commands.required = True
    commands.add_parser("status", help="show the paths and the current status line")
    step = commands.add_parser("wire", help="use the installed HUD as the status line")
    step.add_argument("--replace", action="store_true", help="replace another status line")
    step = commands.add_parser("preset", help="apply a preset")
    step.add_argument("name", choices=list(config_mod.PRESETS))
    step.add_argument("--if-missing", action="store_true", help="only without a config file")
    for name, text, metavar, nargs in (
        ("set", "save options", "KEY=VALUE", "+"),
        ("unset", "return options to their default", "KEY", "+"),
        ("statusline", "save options of Claude Code's statusLine setting", "KEY=VALUE", "+"),
        ("preview", "render sample data, without saving the options", "KEY=VALUE", "*"),
    ):
        step = commands.add_parser(name, help=text)
        step.add_argument("options", nargs=nargs, metavar=metavar)
    args = parser.parse_args(argv)
    if args.step == "status":
        status()
    elif args.step == "wire":
        wire(args.replace)
    elif args.step == "preset":
        preset(args.name, args.if_missing)
    else:
        steps = {
            "set": set_options,
            "unset": unset_options,
            "statusline": statusline,
            "preview": preview,
        }
        steps[args.step](args.options)
