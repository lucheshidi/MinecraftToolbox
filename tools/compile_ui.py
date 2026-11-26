# -*- coding: utf-8 -*-
"""Compile every ``src/ui/*.ui`` into ``src/ui/ui_<name>.py`` with pyside6-uic.

Usage (from anywhere): python tools/compile_ui.py
Edit the .ui files, never the generated ui_*.py.
"""
import shutil
import subprocess
import sys
from pathlib import Path

UI_DIR = Path(__file__).resolve().parent.parent / "src" / "ui"


def main() -> int:
    uic = shutil.which("pyside6-uic")
    cmd = [uic] if uic else [sys.executable, "-m", "PySide6.scripts.pyside_tool", "uic"]
    files = sorted(UI_DIR.glob("*.ui"))
    if not files:
        print(f"No .ui files in {UI_DIR}")
        return 1
    for ui in files:
        out = ui.with_name(f"ui_{ui.stem}.py")
        subprocess.run([*cmd, str(ui), "-o", str(out)], check=True)
        print(f"{ui.name} -> {out.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
