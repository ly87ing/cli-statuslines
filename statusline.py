#!/usr/bin/env python3
"""Compatibility entry point for Antigravity CLI checkouts."""

from pathlib import Path
import runpy

if __name__ == "__main__":
    script = Path(__file__).resolve().parent / "antigravity-cli" / "statusline.py"
    runpy.run_path(str(script), run_name="__main__")
