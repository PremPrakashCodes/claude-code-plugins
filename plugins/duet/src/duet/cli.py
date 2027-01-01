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


def _inside(folder: str) -> bool:
    here = os.path.realpath(os.getcwd())
    return os.path.realpath(folder).startswith(os.path.join(here, ""))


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

    for image in args.image:
        if not os.path.isfile(image):
            parser.error(f"no image at {image!r}")
    # `ask` runs without a permission prompt, so it must not write anywhere else.
    if args.save_images and not _inside(args.save_images):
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
    root = ""
    if write:
        root = changes.repository(os.getcwd())
        before = changes.snapshot(root) if root else None
        if before is None:
            parser.error("work needs a git repository, so that changes can be reviewed; use ask")
    old_images = runner.generated_images(resume)

    result = runner.run(
        runner.command(codex, write, args.image, resume, args.model),
        prompt if resume else agreement.first_prompt(prompt),  # a session remembers it
        lambda session: print(f"Session: {session}", flush=True),
    )

    if result.answer:
        print(f"\n{result.answer}")
    images = sorted(runner.generated_images(result.session) - old_images)
    if images and args.save_images:
        try:
            images = runner.save_images(images, args.save_images)
        except OSError as e:
            print(f"\nCould not save the images: {e}", file=sys.stderr)
    _section("Generated images", images)
    if before is not None:  # also after a failure, which can leave half of the work behind
        after = changes.snapshot(root)
        if after is None:
            print("\nCould not list the changed files; check git status.")
        else:
            changed = changes.compare(before, after)
            _section(f"Changed in {root}", changed)
            if not changed:
                print("\nNo files changed.")
    if result.error:
        sys.stdout.flush()
        print(f"\nCodex failed: {result.error}", file=sys.stderr)
        return 1
    return 0
