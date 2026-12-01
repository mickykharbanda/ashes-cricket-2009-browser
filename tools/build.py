#!/usr/bin/env python3
from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.argv[1:1] = ["--game-dir", str(ROOT)]
runpy.run_path(str(ROOT / "kit/tools/build.py"), run_name="__main__")
