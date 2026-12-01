#!/usr/bin/env python3
"""Derive native bring-up inputs without changing the whole-game Ghidra map.

Retain the compiler's .text and functions in pages BoxedWine's decoder used
during the observed startup. Omitted heuristic functions can still be recovered
by direct edges, declared entries and strict table analysis. This observed
startup coverage does not establish complete match or game-mode coverage.
"""
from pathlib import Path
import hashlib
import json
import tomllib

import pefile

ROOT = Path(__file__).resolve().parents[1]


def main():
    config = tomllib.loads((ROOT / 'game.toml').read_text())
    executable = ROOT / config['game']['developer_exe']
    digest = hashlib.sha256(executable.read_bytes()).hexdigest()
    if digest != config['game']['sha256']:
        raise SystemExit('Executable identity mismatch')
    image = pefile.PE(str(executable))
    observed = json.loads((ROOT / 'native-inputs/startup-pages.json').read_text())
    if observed['executable_sha256'] != digest:
        raise SystemExit('Recorded startup observations belong to another executable')
    used = set(observed['code_pages'])
    original = ROOT / 'analysis/decompiled/Cricket2009.exe'
    destination = ROOT / 'analysis/native-inputs/Cricket2009.exe'
    destination.mkdir(parents=True, exist_ok=True)
    functions = destination / 'functions'
    if not functions.exists():
        functions.symlink_to(original / 'functions', target_is_directory=True)
    lines = (original / 'functions.tsv').read_text().splitlines()
    selected, omitted = [lines[0]], []
    for line in lines[1:]:
        address = int(line.split('\t', 1)[0], 16)
        section = image.get_section_by_rva(address - image.OPTIONAL_HEADER.ImageBase)
        name = section.Name.rstrip(b'\0').decode() if section else ''
        if name == '.text' or address & ~4095 in used or address == config['game']['entry_point']:
            selected.append(line)
        else:
            omitted.append(dict(address=f'{address:08x}', section=name))
    (destination / 'functions.tsv').write_text('\n'.join(selected) + '\n')
    (destination / 'selection.json').write_text(json.dumps(dict(
        executable_sha256=digest, original_functions=len(lines)-1, selected_functions=len(selected)-1,
        omitted=omitted, observed_state='working BoxedWine startup/title screen',
        limitations='Startup observation only. Runtime-required omitted code remains subject to recovery and validation.'), indent=2) + '\n')
    print(f'Native bring-up map: {len(selected)-1} selected functions; {len(omitted)} omitted heuristic functions; whole map preserved')


if __name__ == '__main__':
    main()
