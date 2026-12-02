#!/usr/bin/env python3
"""Drive an already-started Chrome match through the isolated Playwright CLI.

Only ordinary keyboard events are sent. Retain screenshots and OCR for an
independent visual result check; this does not change guest code or scores.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
CLI = Path.home() / '.codex/skills/playwright/scripts/playwright_cli.sh'
RESULT = r'\b(?:won|wins?)\s+(?:the\s+match\s+)?by\b|match\s+(?:drawn|tied)|victory|defeat'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--session', default='ashes-aot')
    parser.add_argument('--cli-dir', type=Path, default=ROOT,
                        help='Working directory used to open the Playwright CLI session')
    parser.add_argument('--steps', type=int, default=1000)
    parser.add_argument('--jpeg', action='store_true', help='Retain smaller JPEG evidence images')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if not 1 <= args.steps <= 2000:
        parser.error('--steps must be between 1 and 2000')
    ocr = shutil.which('tesseract')
    if not CLI.is_file() or not ocr:
        parser.error('Playwright CLI skill and tesseract are required')
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    # CDP keyboard events do not count as Mac desktop activity. Keep a long
    # headed-browser test awake; the assertion ends automatically with us.
    awake = shutil.which('caffeinate')
    if awake:
        subprocess.Popen([awake, '-d', '-i', '-w', str(os.getpid())],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    journal = out / 'inputs.jsonl'
    snippet = out / 'control.js'
    image_suffix = '.jpg' if args.jpeg else '.png'
    image_options = {'type': 'jpeg', 'quality': 85} if args.jpeg else {'type': 'png'}
    last_frame = None
    stale_frames = 0

    def submit(key, name):
        nonlocal last_frame, stale_frames
        png = out / f'{name}{image_suffix}'
        # A fresh snippet is passed as a file, avoiding shell interpolation.
        snippet.write_text('''async (page) => {
  if (FIRST) await page.bringToFront();
  const frames = page.frames();
  const game = frames.find(f => /\\/ashes2009\\/runtime\\.html(?:[?#]|$)/.test(f.url()))
    || (/\\/ashes2009\\/mobile(?:\\.html)?(?:[?#]|$)/.test(page.url()) ? page.mainFrame() : null);
  if (!game || !/^http:\\/\\/(?:localhost|127\\.0\\.0\\.1):/.test(page.url()))
    throw new Error("The isolated local Ashes runtime is not open");
  await game.locator("#canvas").focus();
  await page.keyboard.down(KEY);
  try { await page.waitForTimeout(200); }
  finally { await page.keyboard.up(KEY); }
  await page.waitForTimeout(400);
  await page.screenshot({path: PNG, timeout:15000, ...SHOT_FORMAT});
  const state = await game.evaluate(() => ({
    status:document.querySelector("#status")?.textContent || "",
    log:(window.recompLog || []).slice(-60)
  }));
  if (/The game stopped|graphics device was lost/.test(state.status) ||
      state.log.some(line => /call to unknown target|unmodelled SSE instruction|no block entry|guest process exited|TerminateProcess[(]|raising an access violation/.test(line)))
    throw new Error(JSON.stringify(state));
  return state;
}'''.replace('FIRST', 'true' if last_frame is None else 'false')
        .replace('KEY', json.dumps(key)).replace('PNG', json.dumps(str(png)))
        .replace('SHOT_FORMAT', json.dumps(image_options)))
        result = subprocess.run([str(CLI), '--session', args.session, 'run-code',
                                 '--filename', str(snippet)], cwd=args.cli_dir.resolve(),
                                capture_output=True, text=True, timeout=60)
        (out / f'{name}.log').write_text(result.stdout + result.stderr)
        if result.returncode or '### Error' in result.stdout:
            raise RuntimeError(f'Browser input failed; inspect {out / (name + ".log")}')
        digest = hashlib.sha256(png.read_bytes()).digest()
        stale_frames = stale_frames + 1 if digest == last_frame else 0
        last_frame = digest
        if stale_frames >= 40:
            raise RuntimeError(f'No rendered frame changes in 40 captures; inspect {png}')
        text = subprocess.run([ocr, str(png), 'stdout', '--psm', '11'],
                              capture_output=True, text=True, timeout=20, check=True).stdout
        record = dict(capture=name, key=key, wall_time=time.time(), text=text)
        with journal.open('a') as output:
            output.write(json.dumps(record) + '\n')
        if re.search(RESULT, text, re.I):
            result_image = out / f'observed-match-result{image_suffix}'
            shutil.copy2(png, result_image)
            (out / 'observed-match-result.json').write_text(json.dumps(record, indent=2))
            print('Observed result; independently inspect:', result_image, flush=True)
            print(text, flush=True)
            return True, text
        return False, text

    for index in range(args.steps):
        for phase, key in [('direction', 'ArrowRight'), ('confirm', 'Enter')]:
            finished, text = submit(key, f'{index:04d}_{phase}')
            if finished:
                return 0
            if re.search(r'\bRUN\b', text):
                finished, _ = submit('ArrowUp', f'{index:04d}_{phase}_run')
                if finished:
                    return 0
        if index % 10 == 0:
            print(f'Input cycle {index}; latest OCR: {text.strip()[:200]}', flush=True)
    print('Input budget ended without an observed result; browser retained.', flush=True)
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
