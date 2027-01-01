"""Run one Codex turn and collect what it said."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

_ERROR_CHARS = 2000
_IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".webp", ".gif"}


@dataclass
class Result:
    session: str = ""
    answer: str = ""
    error: str = ""  # empty when the turn succeeded


def command(
    codex: str, write: bool, folder: str, images: list[str], resume: str = "", model: str = ""
) -> list[str]:
    """The prompt is not part of it; Codex reads that from stdin."""
    # A resumed session would otherwise work in the folder it started in, even another project.
    args = [codex, "exec", "--json", "--skip-git-repo-check", "--cd", folder]
    # ``--image`` takes every value after it, even "resume", so another option must follow.
    args += [f"--image={os.path.abspath(i)}" for i in images]
    # Always explicit, because the user's Codex config may allow more.
    args += ["--sandbox", "workspace-write" if write else "read-only"]
    if not write:  # the user's rules can let commands run outside the sandbox
        args.append("--ignore-rules")
    if model:
        args += ["--model", model]
    if resume:
        args += ["resume", resume]
    return args


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _str(value: Any) -> str:
    return value if isinstance(value, str) else ""


def _event(line: bytes) -> dict[str, Any]:
    try:
        return _dict(json.loads(line.decode("utf-8", "replace")))
    except (RecursionError, ValueError):
        return {}


def run(args: list[str], prompt: str, on_session: Callable[[str], None]) -> Result:
    """``on_session`` gets the session id at the start, so an interrupted run can be resumed."""
    result = Result()
    last_error = ""
    completed = False
    with tempfile.TemporaryFile() as stderr:
        with subprocess.Popen(
            args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr
        ) as process:
            assert process.stdin and process.stdout
            try:
                process.stdin.write(prompt.encode("utf-8", "replace"))
                process.stdin.close()
            except OSError:  # Codex quit without reading; its error says why
                pass
            for line in process.stdout:
                event = _event(line)
                kind = event.get("type")
                item = _dict(event.get("item"))
                if kind == "thread.started" and not result.session:
                    result.session = _str(event.get("thread_id"))
                    on_session(result.session)
                elif kind == "item.completed" and item.get("type") == "agent_message":
                    # Progress notes come first, the final answer last.
                    result.answer = _str(item.get("text")).strip() or result.answer
                elif kind == "turn.completed":
                    completed = True
                elif kind == "turn.failed":
                    last_error = _str(_dict(event.get("error")).get("message")) or last_error
                elif kind == "error":  # also sent for problems that a retry solves
                    last_error = _str(event.get("message")) or last_error
        if process.returncode != 0 or not completed:
            stderr.seek(0)
            log = stderr.read().decode("utf-8", "replace").strip()
            fallback = f"Codex stopped early (exit code {process.returncode})."
            result.error = last_error or log[-_ERROR_CHARS:] or fallback
    return result


def save_image(image: str, folder: str) -> str:
    """Copy it to ``folder`` as codex-1.png or the next free number, never replacing a file."""
    os.makedirs(folder, exist_ok=True)
    number = 0
    with open(image, "rb") as source:
        while True:
            number += 1
            path = os.path.join(folder, f"codex-{number}{os.path.splitext(image)[1]}")
            try:
                target = open(path, "xb")
            except FileExistsError:
                continue
            try:
                with target:
                    shutil.copyfileobj(source, target)
            except OSError:
                os.remove(path)  # half an image is worse than none
                raise
            return path


def generated_images(session: str) -> set[str]:
    """Codex keeps the images it generates in its own folder, one subfolder per session."""
    home = os.environ.get("CODEX_HOME") or os.path.join(os.path.expanduser("~"), ".codex")
    if not session:
        return set()
    try:
        folder = Path(home) / "generated_images" / session
        return {
            str(p)
            for p in folder.iterdir()
            if p.suffix.lower() in _IMAGE_TYPES and p.is_file() and not p.is_symlink()
        }
    except OSError:
        return set()
