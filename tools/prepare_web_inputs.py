#!/usr/bin/env python3
"""Stage pinned local game inputs for automatic browser hosting, without external symlinks."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'kit/tools'))
import game_config


def digest(path):
    result = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(1024 * 1024), b''):
            result.update(block)
    return result.hexdigest()


def main():
    cfg = game_config.load(ROOT)
    source = cfg['developer_exe_path'].parent
    dest = ROOT / 'original/web-game'
    if digest(cfg['developer_exe_path']) != cfg['game']['sha256']:
        raise SystemExit('The game executable differs from its pinned identity')
    selected = [cfg['developer_exe_path']]
    for module in cfg['aux_modules']:
        path = source / module['name']
        if not path.is_file():
            raise SystemExit(f'Missing native runtime DLL: {path}')
        if digest(path) != module['sha256']:
            raise SystemExit(f'Runtime DLL differs from its pinned identity: {path}')
        selected.append(path)
    for directory in sorted(set(cfg['setup']['required_dirs']) | {'videos'}):
        path = source / directory
        if not path.is_dir():
            if directory in cfg['setup']['required_dirs']:
                raise SystemExit(f'Missing original game directory: {path}')
            continue
        selected.extend(sorted(path.rglob('*')))
    dest.mkdir(parents=True, exist_ok=True)
    records = []
    for path in selected:
        if not path.is_file() or path.name.startswith('.'):
            continue
        relative = path.relative_to(source)
        target = dest / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.is_symlink():
            raise SystemExit(f'Web staging must not contain external symlinks: {target}')
        if target.exists():
            if target.samefile(path):
                method = 'existing hardlink'
            elif target.stat().st_size == path.stat().st_size and digest(target) == digest(path):
                method = 'existing copy'
            else:
                raise SystemExit(f'Existing staged file differs; original preserved: {target}')
        else:
            try:
                os.link(path.resolve(), target)
                method = 'hardlink'
            except OSError:
                shutil.copy2(path, target)
                method = 'copy'
        records.append(dict(path=relative.as_posix(), size=target.stat().st_size, method=method))
    output = ROOT / 'build/web-input-staging.json'
    output.parent.mkdir(exist_ok=True)
    # Replace the report atomically; opening an offloaded iCloud file for writing
    # can otherwise wait for an unnecessary download of the previous report.
    with tempfile.NamedTemporaryFile(mode='w', dir=output.parent, delete=False) as report:
        json.dump(dict(files=records), report, indent=2)
    os.replace(report.name, output)
    print(f'Staged {len(records)} pinned game files at {dest}; original bytes unchanged')


if __name__ == '__main__':
    main()
