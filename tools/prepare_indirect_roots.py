#!/usr/bin/env python3
"""Declare validated original stack wrappers and their native continuations.

Only accept the two audited stack-dispatch shapes. Read the pinned EXE and
Ghidra instruction records; never patch code or seed the inline metadata.
"""
from pathlib import Path
import hashlib
import json
import re
import struct
import subprocess
import tomllib

import pefile
import prepare_dispatch_roots
from prepare_vtable_roots import collect_vtables

ROOT = Path(__file__).resolve().parents[1]
DISPATCHER = 0x00caf6a0
# All four observed native stack stubs are in this cluster. Other matching
# wrapper clusters have not established the same continuation contract.
ACTIVE_WRAPPERS = (0x01740000, 0x01741000)


def stack_stub(data, address):
    """Return the metadata address only when the original transfer is proven."""
    if len(data) >= 10 and data[0] == 0x68 and data[5] == 0xe8:
        metadata, = struct.unpack_from('<I', data, 1)
        displacement, = struct.unpack_from('<i', data, 6)
        if metadata == address + 10 and address + 10 + displacement == DISPATCHER:
            return metadata
    if (len(data) >= 26 and data[0] == data[5] == data[10] == 0x68
            and data[15:20] == bytes.fromhex('9c 81 6c 24 04')
            and data[24:26] == bytes.fromhex('9d c3')):
        metadata, = struct.unpack_from('<I', data, 1)
        biased, = struct.unpack_from('<I', data, 11)
        delta, = struct.unpack_from('<I', data, 20)
        if metadata == address + 26 and (biased - delta) & 0xffffffff == DISPATCHER:
            return metadata
    return None


def payload_exits(data, base, sources):
    """Read literal E9 transfers back past each six-byte dispatch detour.

    The displaced original instruction can be longer than six bytes. Match
    only returns inside the x86 maximum instruction-length window; require
    full pinned-image coverage before enabling the resulting candidates.
    """
    windows = {source + offset: source for source in sources for offset in range(6, 16)}
    exits = {source: [] for source in sources}
    for offset in range(len(data) - 4):
        if data[offset] != 0xe9:
            continue
        address = base + offset
        target = address + 5 + struct.unpack_from('<i', data, offset + 1)[0]
        if target in windows:
            exits[windows[target]].append((address, target))
    return exits


def callback_constructor(data, address):
    """Validate the complete literal callback initializer, not arbitrary immediates."""
    rows = []
    offset = 0
    while offset + 10 <= len(data) and data[offset:offset + 2] == b'\xc7\x81':
        field, target = struct.unpack_from('<II', data, offset + 2)
        if field & 3 or not 0x194 <= field <= 0x300 or not 0x00401000 <= target < 0x00a26000:
            return None
        rows.append(dict(instruction=f'{address + offset:08x}', field=field,
                         target=f'{target:08x}'))
        offset += 10
    return rows if rows and data[offset:offset + 1] == b'\xc3' else None


def main():
    cfg = tomllib.loads((ROOT / 'game.toml').read_text())
    executable = ROOT / cfg['game']['developer_exe']
    digest = hashlib.sha256(executable.read_bytes()).hexdigest()
    if digest != cfg['game']['sha256']:
        raise SystemExit('Pinned executable hash mismatch')
    pe = pefile.PE(str(executable))
    base = pe.OPTIONAL_HEADER.ImageBase
    listing = ROOT / 'analysis/decompiled/Cricket2009.exe/functions'
    pattern = r'^([0-9a-f]{8})  JMP dword ptr \[0x(01735[0-9a-f]+)\]$'
    result = subprocess.run(['rg', '--no-filename', '-g', '*.asm', pattern, str(listing)],
                            check=True, capture_output=True, text=True)
    rows = []
    roots = set()
    recognized = 0
    for line in result.stdout.splitlines():
        source, slot = (int(value, 16) for value in re.fullmatch(pattern, line).groups())
        if pe.get_data(source - base, 6) != b'\xff\x25' + struct.pack('<I', slot):
            raise SystemExit(f'Listing instruction differs from EXE at {source:08x}')
        target, = struct.unpack('<I', pe.get_data(slot - base, 4))
        data = pe.get_data(target - base, 32)
        metadata = stack_stub(data, target)
        if metadata is None:
            continue
        recognized += 1
        if not ACTIVE_WRAPPERS[0] <= target < ACTIVE_WRAPPERS[1]:
            continue
        for address in (source, source + 6, target):
            section = pe.get_section_by_rva(address - base)
            if section is None or not section.Characteristics & 0x20000000:
                raise SystemExit(f'Non-executable wrapper address {address:08x}')
        roots.add(target)
        rows.append(dict(source=f'{source:08x}', slot=f'{slot:08x}',
                         target=f'{target:08x}',
                         metadata=f'{metadata:08x}'))
    if len(rows) != 46 or len(roots) != 46:
        raise SystemExit(f'Unexpected audited wrapper coverage: {len(rows)} sites, {len(roots)} roots')
    text = next(section for section in pe.sections if section.Name.rstrip(b'\0') == b'.text')
    exits = payload_exits(text.get_data(), base + text.VirtualAddress,
                          [int(row['source'], 16) for row in rows])
    if sum(len(value) for value in exits.values()) != 49 or any(not value for value in exits.values()):
        raise SystemExit('Original payload-return branch coverage changed')
    for row in rows:
        source = int(row['source'], 16)
        continuations = sorted({target for _, target in exits[source]})
        row['continuations'] = [f'{target:08x}' for target in continuations]
        row['payload_exits'] = [dict(instruction=f'{address:08x}', target=f'{target:08x}')
                                for address, target in exits[source]]
        roots.update(continuations)
    if len(roots) != 93 or (0x0040762b, 0x0043c34a) not in exits[0x0043c343]:
        raise SystemExit('Payload exits do not reproduce the observed native continuation')
    observed = {row['target'] for row in rows}
    if not {'017407a0', '01740780', '01740560', '01740380'} <= observed:
        raise SystemExit('Wrapper set does not reproduce observed native transfers')
    # 0068ffa0 was actually invoked at 00739efc. Its address is assigned as an
    # unaligned instruction immediate, not an aligned data-table pointer. The
    # same original initializer assigns the related commentary predicates.
    callbacks = callback_constructor(pe.get_data(0x00694170 - base, 0x399), 0x00694170)
    if callbacks is None or len(callbacks) != 92 or not any(row['target'] == '0068ffa0' for row in callbacks):
        raise SystemExit('Original callback initializer does not match the observed predicate')
    callback_roots = {int(row['target'], 16) for row in callbacks}
    for target in callback_roots:
        section = pe.get_section_by_rva(target - base)
        if section is None or section.Name.rstrip(b'\0') != b'.text':
            raise SystemExit(f'Callback outside original .text: {target:08x}')
    prepare_dispatch_roots.main()
    directory = ROOT / 'native-inputs'
    handlers = {int(line, 16) for line in (directory / 'dispatch-roots.txt').read_text().splitlines()
                if line and not line.startswith('#')}
    vtables = collect_vtables(pe)
    if not any(row['table'] == '00a2ee04' and '0046c2b0' in row['methods']
               and row['type'] == '.?AVaiActionBatsmanBackUp@@' for row in vtables):
        raise SystemExit('RTTI tables do not reproduce the observed batsman virtual call')
    virtual_roots = {int(target, 16) for row in vtables for target in row['methods']}
    combined = sorted(handlers | roots | callback_roots | virtual_roots)
    (directory / 'native-roots.txt').write_text(
        '# EXE SHA256 ' + digest + '\n' + ''.join(f'{address:08x}\n' for address in combined))
    report = dict(executable_sha256=digest, wrappers=rows, wrapper_roots=len(roots),
                  recognized_wrappers=recognized, combined_roots=len(combined),
                  callback_constructor=callbacks,
                  rtti_vtables=vtables, virtual_method_roots=len(virtual_roots),
                  limitation='Validated execution candidates, not complete gameplay coverage')
    (directory / 'indirect-roots.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f'Enabled {len(rows)} wrappers in the observed cluster; {len(combined)} combined roots')


if __name__ == '__main__':
    main()
