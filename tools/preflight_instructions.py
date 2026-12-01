#!/usr/bin/env python3
"""Inventory listed-function emission errors without waiting for discovery.

This is an early diagnostic only: it does not resolve omitted code, prove
jump-table coverage, compile generated C, or establish runtime correctness.
The complete strict translator must still pass before building the game.
"""
from collections import Counter
import json
from pathlib import Path
from types import SimpleNamespace
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'kit/tools/recomp'))
import translate as T


def main():
    T.configure(T.game_config.load(ROOT))
    image = T.Image(T.BINARY)
    entries = T.load_functions()
    translator = T.Translator(image, {row[0] for row in entries}, SimpleNamespace(eager_flags=False))
    failures = []
    for count, (address, name, byte_count, path) in enumerate(entries, 1):
        try:
            function = T.Function(address, name, byte_count, T.parse_listing(path))
            function.measure(image)
            translator.prepare(function)
            translator.translate(function)
        except Exception as error:
            failures.append(dict(address=f'{address:08x}', name=name,
                                 error_type=type(error).__name__, message=str(error)))
        if count % 1000 == 0:
            print(f'Checked {count}/{len(entries)} listed functions; {len(failures)} emission errors', flush=True)
    result = dict(functions=len(entries), errors=failures,
                  limitations='Listed functions only; strict discovery and runtime validation remain required.')
    destination = ROOT / 'build/instruction-preflight.json'
    destination.write_text(json.dumps(result, indent=2) + '\n')
    print(f'Listed-function preflight: {len(entries)} functions, {len(failures)} errors')
    for message, count in Counter(f['message'] for f in failures).most_common(15):
        print(count, message)
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
