"""Hand a task to OpenAI Codex. The task is read from stdin."""

from __future__ import annotations

import argparse
import os
import re
import shutil
import sys

from . import agreement, changes, runner


def _session(text: str) -> str:
    if not re.fullmatch(r"[0-9A-Za-z][0-9A-Za-z-]*", text):
        raise ValueError
    return text


def _inside(folder: str, here: str) -> bool:
    return os.path.realpath(folder).startswith(os.path.join(here, ""))


def _save(images: list[str], folder: str, here: str) -> list[str]:
    """Where each image is now: its copy, or the original if it couldn't be copied."""
    paths = []
    for image in images:
        try:
            if not _inside(folder, here):  # the folder can be replaced while Codex runs
                raise OSError(f"{folder} is no longer inside the current folder")
            paths.append(os.path.relpath(runner.save_image(image, folder), here))
        except OSError as e:
            print(f"\nCould not save an image: {e}", file=sys.stderr)
            paths.append(image)
    return paths


def _section(title: str, items: list[str]) -> None:
    if items:
        print("\n".join(["", f"{title}:", *(f"- {i}" for i in items)]))


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):  # legacy Windows code pages can't print every answer
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(prog="duet", description=__doc__)
    parser.add_argument(
        "mode", choices=["ask", "work"], help="ask: read only; work: may edit this folder"
    )
    parser.add_argument(
        "--image", action="append", default=[], metavar="FILE", help="attach an image (repeatable)"
    )
    parser.add_argument(
        "--save-images", default="", metavar="DIR", help="copy generated images to this subfolder"
    )
    parser.add_argument("--resume", type=_session, metavar="ID", help="follow up")
    parser.add_argument("--model", default="", help="instead of the one in the Codex config")
    args = parser.parse_args(argv)
    resume = args.resume or ""
    here = os.path.realpath(os.getcwd())
    # Resolved once, so that a path such as new/../../x can't create folders on its way.
    save_to = os.path.realpath(args.save_images) if args.save_images else ""

    for image in args.image:
        if not os.path.isfile(image):
            parser.error(f"no image at {image!r}")
    # Users may allow `ask` for good because it only reads, so it must not write anywhere else.
    if save_to and not _inside(save_to, here):
        parser.error("--save-images needs a folder inside the current one")
    prompt = "" if sys.stdin.isatty() else sys.stdin.buffer.read().decode("utf-8", "replace")
    if not prompt.strip():
        parser.error("give the task on stdin")
    codex = shutil.which("codex")
    if not codex:
        print("The Codex CLI is not installed, or not on the PATH.", file=sys.stderr)
        return 127

    write = args.mode == "work"
    before = None
    root = commit = ""
    if write:
        root = changes.repository(here)
        before = changes.snapshot(root) if root else None
        commit = changes.head(root) if root else ""
        if before is None:
            parser.error("work needs a git repository, so that changes can be reviewed; use ask")
    old_images = runner.generated_images(resume)

    result = runner.run(
        runner.command(codex, write, here, args.image, resume, args.model),
        prompt if resume else agreement.first_prompt(prompt),  # a session remembers it
        lambda session: print(f"Session: {session}", flush=True),
    )

    if result.answer:
        print(f"\n{result.answer}")
    images = sorted(runner.generated_images(result.session) - old_images)
    _section("Generated images", _save(images, save_to, here) if save_to else images)
    if before is not None:  # also after a failure, which can leave half of the work behind
        after = changes.snapshot(root)
        new_commit = changes.head(root)
        if new_commit != commit:
            print(
                f"\nThe current commit changed from {commit or 'none'} to {new_commit or 'none'}."
            )
            print("Review that too; the list below only has uncommitted changes.")
        if after is None:
            print("\nCould not list the changed files; check git status.")
        else:
            changed = changes.compare(before, after)
            _section(f"Changed in {root}", changed)
            if not changed and new_commit == commit:
                print("\nNo files changed.")
    if result.error:
        sys.stdout.flush()
        print(f"\nCodex failed: {result.error}", file=sys.stderr)
        return 1
    return 0
