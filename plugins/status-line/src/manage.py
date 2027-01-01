#!/usr/bin/env python3
"""No-install entry point for the setup and configuration steps. See ``hud.manage``."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from hud.manage import main  # noqa: E402

if __name__ == "__main__":
    main()
