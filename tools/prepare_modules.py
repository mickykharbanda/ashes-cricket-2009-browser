#!/usr/bin/env python3
"""Prepare private, non-overlapping PE analysis copies; preserve all originals.

FMOD Ex uses ordinary UPX compression. Unpack only a derived analysis copy.
Rebase module copies using their PE relocation tables before translation so
several libraries with the same preferred base can coexist in one guest arena.
"""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

import pefile

ROOT = Path(__file__).resolve().parents[1]
WINE = Path('/Users/micky/Applications/Ashes 2009.app/Contents/SharedSupport/wine/lib/wine/i386-windows')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    destination = ROOT / 'original/aux'
    destination.mkdir(parents=True, exist_ok=True)
    specs = [
        ('msvcrt.dll', WINE, 0x10000000),
        ('msvcr80.dll', WINE, 0x11000000),
        ('msvcp80.dll', WINE, 0x12000000),
        ('fmodex.dll', ROOT / 'original/game', 0x13000000),
        ('fmod_event.dll', ROOT / 'original/game', 0x14000000),
        ('fmod_event_net.dll', ROOT / 'original/game', 0x15000000),
        ('ucrtbase.dll', WINE, 0x16000000),
        ('d3dx9_30.dll', WINE, 0x17000000),
    ]
    manifest = []
    for name, parent, base in specs:
        source = parent / name
        if not source.is_file():
            raise SystemExit('Required module missing: ' + str(source))
        original_hash = sha(source)
        with tempfile.TemporaryDirectory(prefix='ashes-module-') as temporary:
            working = Path(temporary) / name
            image = pefile.PE(str(source))
            packed = any(s.Name.rstrip(b'\0') == b'UPX0' for s in image.sections)
            if packed:
                upx = shutil.which('upx')
                if not upx:
                    raise SystemExit('UPX is needed for the compressed FMOD analysis copy')
                subprocess.run([upx, '-d', '-o', str(working), str(source)], check=True)
            else:
                shutil.copy2(source, working)
            before = working.read_bytes()
            parsed = pefile.PE(data=before)
            expected_imports = [(d.dll, [(i.name, i.ordinal) for i in d.imports])
                                for d in getattr(parsed, 'DIRECTORY_ENTRY_IMPORT', [])]
            # Parse only base relocations while rewriting. A fully parsed PE
            # serializes ImportData.address back into IAT slots, replacing the
            # name RVAs with loaded virtual addresses and corrupting the file.
            image = pefile.PE(data=before, fast_load=True)
            image.parse_data_directories(directories=[5])
            previous_base = image.OPTIONAL_HEADER.ImageBase
            if previous_base != base:
                if not hasattr(image, 'DIRECTORY_ENTRY_BASERELOC'):
                    raise SystemExit('No relocations available: ' + name)
                image.relocate_image(base)
            target = destination / name
            image.write(str(target))
            restored = pefile.PE(str(target), fast_load=True)
            restored.parse_data_directories(directories=[5])
            if base != previous_base:
                restored.relocate_image(previous_base)
            if restored.write() != before:
                raise SystemExit('Module relocation round-trip changed unrelated bytes: ' + name)
        verified = pefile.PE(str(target))
        if verified.OPTIONAL_HEADER.ImageBase != base or sha(source) != original_hash:
            raise SystemExit('Module preparation verification failed: ' + name)
        actual_imports = [(d.dll, [(i.name, i.ordinal) for i in d.imports])
                          for d in getattr(verified, 'DIRECTORY_ENTRY_IMPORT', [])]
        if actual_imports != expected_imports:
            raise SystemExit('Relocation changed DLL imports: ' + name)
        manifest.append({
            'name': name, 'source': str(source.resolve()), 'source_sha256': original_hash,
            'path': str(target.relative_to(ROOT)), 'sha256': sha(target),
            'base': base, 'size': verified.OPTIONAL_HEADER.SizeOfImage,
            'entry': base + verified.OPTIONAL_HEADER.AddressOfEntryPoint,
            'upx_unpacked': packed,
            'static_tls': hasattr(verified, 'DIRECTORY_ENTRY_TLS'),
            'exports': len(verified.DIRECTORY_ENTRY_EXPORT.symbols),
            'forwarders': sum(bool(e.forwarder) for e in verified.DIRECTORY_ENTRY_EXPORT.symbols),
            'imports': {d.dll.decode().lower(): len(d.imports) for d in getattr(verified, 'DIRECTORY_ENTRY_IMPORT', [])},
        })
    for left, right in zip(manifest, manifest[1:]):
        if left['base'] + left['size'] > right['base']:
            raise SystemExit('Prepared module address ranges overlap')
    out = ROOT / 'build/import-audit/modules.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest, indent=2) + '\n')
    # A separate native installation keeps rebased libraries beside an exact
    # copy of the pinned EXE. The original installation remains untouched.
    native = ROOT / 'original/native-game'
    native.mkdir(parents=True, exist_ok=True)
    source_exe = ROOT / 'original/game/Cricket2009.exe'
    target_exe = native / 'Cricket2009.exe'
    if target_exe.exists() and sha(target_exe) != sha(source_exe):
        raise SystemExit('Preserving an unexpected native EXE: ' + str(target_exe))
    if not target_exe.exists():
        shutil.copy2(source_exe, target_exe)
    data_link = native / 'final'
    if not data_link.exists():
        data_link.symlink_to((ROOT / 'original/game/final').resolve(), target_is_directory=True)
    for module in manifest:
        shutil.copy2(ROOT / module['path'], native / module['name'])
    lines = ['# Generated from verified private PE analysis copies.']
    for module in manifest:
        key = module['name'].removesuffix('.dll')
        lines += ['', '[modules.aux.' + key + ']',
                  'name = ' + json.dumps(module['name']),
                  'path = ' + json.dumps(module['path']),
                  'sha256 = ' + json.dumps(module['sha256']),
                  'base = 0x%08x' % module['base'], 'size = 0x%08x' % module['size'],
                  'listings = ' + json.dumps('analysis/modules/' + module['name'])]
    (ROOT / 'build/import-audit/modules.toml').write_text('\n'.join(lines) + '\n')
    print('Prepared %d private library copies; original hashes unchanged' % len(manifest))


if __name__ == '__main__':
    main()
