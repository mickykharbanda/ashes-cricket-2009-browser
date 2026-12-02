#!/usr/bin/env python3
"""Capture toolkit changes, including explicitly authored new source files."""
from pathlib import Path
import subprocess
import os
import tempfile

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / 'kit'
BASE = '560a8a8'
ADDED = ('web/player/diagnostics.js', 'web/player/touch-controls.js', 'cmake/WasmTailTests.cmake',
         'tools/recomp/tests/write_tail_fixture.py', 'tools/recomp/tests/verify_tail_fixture.py',
         'tools/recomp/finish_wasm.py', 'tools/recomp/split_wasm.py',
         'tools/recomp/tests/test_split_wasm.py', 'web/player/split-loader.js',
         'platform/tests/web_memory_tests.cpp',
         'tools/recomp/tests/test_compact_entries.py', 'docs/compact-entries.md')


def main():
    patch = subprocess.check_output(['git', 'diff', '--binary', BASE], cwd=KIT)
    for name in ADDED:
        tracked = subprocess.run(['git', 'ls-files', '--error-unmatch', name],
                                 cwd=KIT, capture_output=True)
        if tracked.returncode == 0:
            continue  # Already included by the ordinary diff.
        added = subprocess.run(['git', 'diff', '--no-index', '--binary', '--', '/dev/null', name],
                               cwd=KIT, capture_output=True)
        if added.returncode not in (0, 1):
            raise RuntimeError(added.stderr.decode())
        patch += added.stdout
    dest = ROOT / 'patches/recomp-kit-ashes.patch'
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as staged:
        staged.write(patch)
    os.replace(staged.name, dest)
    subprocess.run(['git', 'apply', '--reverse', '--check', str(dest)], cwd=KIT, check=True)
    print(f'Captured and reverse-checked {len(patch)} source patch bytes at {dest}')


if __name__ == '__main__':
    main()
