#!/usr/bin/env python3
"""Drive a live native smoke run using ordinary keys and retained frame/OCR evidence.

Requires probe_native_boot.py --gpu --control and a startup script ending in
`dump ready_for_control`, without quit. This does not edit guest memory or scores.
"""
import argparse
import json
import io
import os
from pathlib import Path
import re
import select
import shutil
import subprocess
import time

from PIL import Image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case', type=Path, required=True)
    parser.add_argument('--steps', type=int, default=600)
    parser.add_argument('--pipe-captures', action='store_true',
                        help='Stream POSIX captures directly into retained PNG evidence')
    args = parser.parse_args()
    if not 1 <= args.steps <= 2000:
        parser.error('--steps must be between 1 and 2000')
    if args.pipe_captures and not hasattr(os, 'mkfifo'):
        parser.error('--pipe-captures requires POSIX named pipes')
    case = args.case.resolve()
    ocr = shutil.which('tesseract')
    if not ocr:
        parser.error('tesseract is required for observed screen checks')
    frames = case / 'frames'
    token = str(time.time_ns())[-12:]
    control = case / 'commands.script'
    journal = case / f'match-driver-{token}.jsonl'

    def await_frame(name, seconds=60):
        path = frames / f'smoke_{name}_present.ppm'
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if path.is_file():
                try:
                    with Image.open(path) as source:
                        source.load()
                        return source.copy()
                except OSError:
                    pass  # A file may exist while its final rows are written.
            if (case / 'result.json').is_file():
                raise RuntimeError('Native run ended: ' + (case / 'result.json').read_text())
            time.sleep(0.1)
        raise TimeoutError(f'No completed capture {name}; inspect {case / "boot.log"}')

    def submit(key, name):
        descriptor = None
        if args.pipe_captures:
            fifo = frames / f'smoke_{name}_present.ppm'
            os.mkfifo(fifo)
            descriptor = os.open(fifo, os.O_RDONLY | os.O_NONBLOCK)
        text = (f'key {key} down\nwait 200\nkey {key} up\n'
                f'wait 400\ndump {name}\n')
        temp = control.with_suffix('.tmp')
        temp.write_text(text)
        temp.replace(control)
        if descriptor is None:
            image = await_frame(name)
        else:
            payload = bytearray()
            deadline = time.monotonic() + 60
            try:
                while time.monotonic() < deadline:
                    try:
                        block = os.read(descriptor, 1024 * 1024)
                    except BlockingIOError:
                        select.select([descriptor], [], [], min(1.0, max(0, deadline - time.monotonic())))
                        continue
                    if block:
                        payload.extend(block)
                    elif payload:
                        break
                    else:
                        if (case / 'result.json').is_file():
                            raise RuntimeError('Native run ended: ' + (case / 'result.json').read_text())
                        time.sleep(0.05)
                else:
                    raise TimeoutError(f'No streamed capture {name}; inspect {case / "boot.log"}')
            finally:
                os.close(descriptor)
                # Remove our empty IPC endpoint; the captured pixels are
                # retained as PNG below, never as a temporary disk PPM.
                if fifo.is_fifo():
                    fifo.unlink()
            with Image.open(io.BytesIO(payload)) as source:
                source.load()
                image = source.copy()
        png = frames / f'smoke_{name}_present.png'
        image.save(png, compress_level=3)
        result = subprocess.run([ocr, str(png), 'stdout', '--psm', '11'],
                                capture_output=True, text=True, timeout=20, check=True)
        text = result.stdout
        record = dict(capture=name, key=key, wall_time=time.time(), text=text)
        with journal.open('a') as output:
            output.write(json.dumps(record) + '\n')
        if re.search(r'\b(?:won|wins?)\s+(?:the\s+match\s+)?by\b|match\s+(?:drawn|tied)|victory|defeat', text, re.I):
            proof = case / 'observed-match-result.png'
            image.save(proof)
            (case / 'observed-match-result.json').write_text(json.dumps(record, indent=2))
            print('Observed result screen:', text.strip(), '\nProof:', proof, flush=True)
            return True, text
        return False, text

    await_frame('ready_for_control', seconds=240)
    print('Live native input ready:', case, flush=True)
    for index in range(args.steps):
        for phase, key in [('direction', 'RIGHT'), ('confirm', 'RETURN')]:
            finished, text = submit(key, f'live_{token}_{index:04d}_{phase}')
            if finished:
                return 0  # Leave the result visible for independent verification.
            if re.search(r'\bRUN\b', text):
                finished, _ = submit('UP', f'live_{token}_{index:04d}_{phase}_run')
                if finished:
                    return 0
        if index % 10 == 0:
            print(f'Input cycle {index}; latest screen: {text.strip()[:240]}', flush=True)
    print('Input budget ended without an observed result; the run remains available for inspection.', flush=True)
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
