#!/usr/bin/env python3
"""Recover original interpreter handler roots from its encoded dispatch table.

Reads the pinned private EXE. It does not patch code or replace the interpreter.
The arithmetic is from 01d501ae..01d501da: four-byte table index, ROR 22,
then add the image-relative dispatcher base recovered by CALL/POP.
"""
from pathlib import Path
import hashlib
import json
import struct
import tomllib
import pefile

ROOT = Path(__file__).resolve().parents[1]
TABLE, COUNT, ROTATE, DISPATCH_BASE = 0x01c20000, 800, 22, 0x01d50000


def main():
    cfg = tomllib.loads((ROOT / 'game.toml').read_text())
    path = ROOT / cfg['game']['developer_exe']
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != cfg['game']['sha256']:
        raise SystemExit('Pinned executable hash mismatch')
    pe = pefile.PE(str(path))
    base = pe.OPTIONAL_HEADER.ImageBase
    def word(address):
        return struct.unpack('<I', pe.get_data(address - base, 4))[0]
    targets = []
    for index in range(COUNT):
        value = word(TABLE + index * 4)
        rotated = ((value >> ROTATE) | (value << (32 - ROTATE))) & 0xffffffff
        target = (rotated + DISPATCH_BASE) & 0xffffffff
        section = pe.get_section_by_rva(target - base)
        if not value or not section or not section.Characteristics & 0x20000000:
            raise SystemExit(f'Dispatch slot {index} does not point into executable code')
        if section.Name.rstrip(b'\0') != b'.securom':
            raise SystemExit(f'Dispatch slot {index} points outside the observed interpreter region')
        targets.append(target)
    if word(TABLE + COUNT * 4) != 0 or len(set(targets)) != COUNT:
        raise SystemExit('Dispatch table boundary or uniqueness changed')
    # Independently walk the exact bytecode pointer from the failed native run.
    bytecode = word(0x017407aa)
    observed_index = word(bytecode + 4) ^ 0x48371826
    if observed_index != 356 or targets[observed_index] != 0x01cc1e75:
        raise SystemExit('Decoded table does not reproduce the observed native jump')
    directory = ROOT / 'native-inputs'
    directory.mkdir(exist_ok=True)
    (directory / 'dispatch-roots.txt').write_text(
        '# EXE SHA256 ' + digest + '\n' + ''.join(f'{target:08x}\n' for target in targets))
    report = dict(executable_sha256=digest, source_table=f'{TABLE:08x}', count=COUNT,
                  rotate_right=ROTATE, add_base=f'{DISPATCH_BASE:08x}',
                  observed_bytecode=f'{bytecode:08x}', observed_index=observed_index,
                  observed_target=f'{targets[observed_index]:08x}',
                  targets=[f'{target:08x}' for target in targets],
                  limitation='Proven handler roots; translation and execution remain to be tested')
    (directory / 'dispatch-roots.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f'Recovered {COUNT} distinct interpreter handlers; observed slot {observed_index} matches')


if __name__ == '__main__':
    main()
