#!/usr/bin/env python3
"""Entry point: runs the sibling ``scaffold`` package without an install."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from scaffold.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
