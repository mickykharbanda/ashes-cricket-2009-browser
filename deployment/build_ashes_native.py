#!/usr/bin/env python3
"""Add the actual Ashes browser port to a preserved public-site snapshot.

Game files and the engine are verified, then split into Pages-sized objects.
This prepares a release; it never publishes or replaces another game route.
"""
import argparse
import gzip
import hashlib
import importlib.util
import json
import mimetypes
import shutil
import sys
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 20 * 1024 * 1024


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--recomp', type=Path, default=ROOT.parent / 'ashes-recomp')
    p.add_argument('--runtime', type=Path, required=True)
    p.add_argument('--base', type=Path, default=ROOT / 'output/deploy-c11fix')
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    recomp, runtime, base, out = [v.resolve() for v in
                                 (args.recomp, args.runtime, args.base, args.out)]
    stamp = json.loads((runtime / 'Ashes2009Native.wasm.tail.json').read_text())
    engine_sha = sha(runtime / 'Ashes2009Native.wasm')
    if stamp['sha256'] != engine_sha:
        raise ValueError('The engine does not match its finalized build stamp')
    build_id = engine_sha[:12]
    mobile_manifest = runtime / 'mobile-split.json'
    mobile = json.loads(mobile_manifest.read_text()) if mobile_manifest.is_file() else None
    if mobile:
        if mobile['originalSha256'] != engine_sha:
            raise ValueError('Mobile modules do not match the desktop engine')
        for item in mobile['files']:
            path = runtime / item['file']
            if sha(path) != item['sha256'] or path.stat().st_size != item['bytes']:
                raise ValueError('Mobile artifact verification failed: ' + item['file'])
        # A mobile bootstrap changes the runtime even when desktop code stays
        # identical. Keep immutable release URLs distinct for both variants.
        build_id = hashlib.sha256((engine_sha + sha(mobile_manifest)).encode()).hexdigest()[:12]
    if not (base / 'mobile/release.json').is_file():
        raise ValueError('The reviewed full-site baseline is missing')
    if not out.exists():
        shutil.copytree(base, out)
    game_out = out / 'ashes'
    game_out.mkdir(exist_ok=True)
    if (ROOT / 'hosting/.well-known').is_dir():
        shutil.copytree(ROOT / 'hosting/.well-known', out / '.well-known', dirs_exist_ok=True)
    templates = ROOT / 'hosting/ashes-native'
    if (templates / 'install').is_dir():
        shutil.copytree(templates / 'install', game_out / 'install', dirs_exist_ok=True)
    for f in templates.iterdir():
        if f.is_file() and f.name not in ('sw.js', 'player.html', 'home-card.html', 'README.md', 'launch.html'):
            shutil.copy2(f, game_out / f.name)

    sys.path.insert(0, str(recomp / 'kit/tools'))
    spec = importlib.util.spec_from_file_location('ashes_web_launcher', recomp / 'kit/tools/web_launcher.py')
    launcher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(launcher)
    release = game_out / 'play' / build_id
    release.mkdir(parents=True, exist_ok=True)
    games = launcher.build([recomp], release)
    routes = launcher.hosted_assets(games, {'ashes2009': recomp / 'original/web-game'}, release)
    virtual_base = f'/ashes/play/{build_id}/assets'
    original_base = '/_game-assets/ashes2009'
    routes = {virtual_base + url.removeprefix(original_base): path for url, path in routes.items()}
    assets = release / 'ashes2009/assets.json'
    catalog = json.loads(assets.read_text())
    for f in catalog['files']:
        f['url'] = virtual_base + f['url'].removeprefix(original_base)
    assets.write_text(json.dumps(catalog, separators=(',', ':')))
    games[0]['assetBase'] = virtual_base
    (release / 'games.json').write_text(json.dumps(games, indent=2))
    # The public route has no library/file-picker page, including on Back.
    (release / 'index.html').write_text('<!doctype html><meta http-equiv="refresh" content="0;url=/ashes/">')
    engine = release / 'ashes2009'
    for name in ('Ashes2009Native.js',):
        shutil.copy2(runtime / name, engine / name)
    if mobile:
        shutil.copy2(runtime / 'Ashes2009Mobile.js', engine / 'Ashes2009Mobile.js')
        shutil.copy2(mobile_manifest, engine / 'mobile-split.json')
        standalone = (runtime / 'mobile.html').read_text()
        standalone = standalone.replace('@APP@', 'Ashes2009Native').replace('@TITLE@', 'Ashes Cricket 2009')
        (engine / 'mobile.html').write_text(standalone)
    for name in ('index.html', 'runtime.html', 'input-hints.js', 'touch-controls.js'):
        source = runtime / name if (runtime / name).is_file() else recomp / 'kit/web/player' / name
        text = source.read_text()
        text = text.replace('@APP@', 'Ashes2009Native').replace('@TITLE@', 'Ashes Cricket 2009')
        if name == 'index.html':
            text = (templates / 'player.html').read_text().replace('@TITLE@', 'Ashes Cricket 2009')
        if name == 'runtime.html':
            needle = '  if (parts.length && parts[parts.length - 1].includes(".")) parts.pop();'
            if needle not in text:
                raise ValueError('The reviewed runtime path resolver changed')
            text = text.replace(needle, needle + '\n  if (parts[parts.length - 1] === "runtime") parts.pop();', 1)
            text = text.replace('a.href = "../";', 'a.href = "/ashes/"; a.target = "_top";', 1)
            if 'function setupFullscreen()' in text:
                # Keep the new touch overlay inside the existing public fullscreen shell.
                # One owner handles both buttons and Alt+Enter, so a second request
                # cannot accidentally nest fullscreen instead of exiting it.
                text = text.replace('const active = () => !!(document.fullscreenElement || document.webkitFullscreenElement);',
                                    'const active = () => !!(document.fullscreenElement || document.webkitFullscreenElement || window.parent.ashesFullscreenActive?.());', 1)
                text = text.replace('const done = Promise.resolve(request.call(stage, { navigationUI: "hide" }));',
                                    'const done = Promise.resolve(window.parent.ashesEnterFullscreen ? window.parent.ashesEnterFullscreen() : request.call(stage, { navigationUI: "hide" }));', 1)
                text = text.replace('  function toggle() {',
                                    '  function toggle() {\n    if (window.parent.ashesFullscreen) { window.parent.ashesFullscreen(); canvas.focus(); return; }', 1)
            else:
                text = text.replace('canvas.addEventListener("contextmenu",', 'window.addEventListener("keydown", e => { if (e.altKey && e.key === "Enter") { e.preventDefault(); window.parent.ashesFullscreen?.(); } });\ncanvas.addEventListener("contextmenu",', 1)
            text = text.replace('  const streamed = await prepareGame(game);', '''  const streamed = await prepareGame(game);
  const root = await navigator.storage.getDirectory();
  const dir = await (await root.getDirectoryHandle(id, {create:true})).getDirectoryHandle('profile', {create:true});
  const file = await dir.getFileHandle('mod-settings.json', {create:true});
  let settings = {};
  const existing = await (await file.getFile()).text();
  if (existing.trim()) settings = JSON.parse(existing);
  settings['host.display/performance_overlay'] = 0;
  const writable = await file.createWritable();
  await writable.write(JSON.stringify(settings));
  await writable.close();''', 1)
        (engine / name).write_text(text)

    manifest_path = game_out / 'pack-manifest.json'
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {'packs': [], 'files': {}}
    manifest.update(version=1, currentBuild=build_id, engineSha256=engine_sha)
    packs = game_out / 'packs'
    packs.mkdir(exist_ok=True)
    indexes = {v['sha256']: i for i, v in enumerate(manifest['packs'])}
    buffer, refs = bytearray(), []

    def flush():
        if not buffer:
            return
        digest = hashlib.sha256(buffer).hexdigest()
        path = packs / (digest + '.bin')
        if not path.exists():
            temporary = path.with_suffix('.tmp')
            temporary.write_bytes(buffer)
            temporary.replace(path)
        if path.stat().st_size != len(buffer):
            raise ValueError('Existing pack has the wrong size: ' + str(path))
        if digest not in indexes:
            indexes[digest] = len(manifest['packs'])
            manifest['packs'].append({'url': '/ashes/packs/' + path.name,
                                      'size': len(buffer), 'sha256': digest})
        for ref in refs:
            ref['pack'] = indexes[digest]
        buffer.clear()
        refs.clear()

    def add_file(url, path, original=None, encoding=None, limit=LIMIT):
        original = original or path
        segments = []
        with path.open('rb') as f:
            while data := f.read(limit - len(buffer)):
                ref = {'pack': None, 'offset': len(buffer), 'length': len(data)}
                segments.append(ref)
                refs.append(ref)
                buffer.extend(data)
                if len(buffer) == limit:
                    flush()
        entry = {'size': original.stat().st_size, 'sha256': sha(original),
                 'type': mimetypes.guess_type(original.name)[0] or 'application/octet-stream',
                 'segments': segments}
        if encoding:
            entry.update(encoding=encoding, encodedSize=path.stat().st_size)
        manifest['files'][url] = entry

    for url, path in sorted(routes.items()):
        add_file(url, path)
    add_file(f'/ashes/play/{build_id}/ashes2009/Ashes2009Native.data', runtime / 'Ashes2009Native.data')
    with tempfile.TemporaryDirectory(prefix='ashes-engine-') as temporary:
        compressed = Path(temporary) / 'engine.gz'
        with (runtime / 'Ashes2009Native.wasm').open('rb') as src, compressed.open('wb') as dst:
            with gzip.GzipFile(filename='', mode='wb', fileobj=dst, mtime=0, compresslevel=6) as encoder:
                shutil.copyfileobj(src, encoder, 1024 * 1024)
        wasm_url = f'/ashes/play/{build_id}/ashes2009/Ashes2009Native.wasm'
        add_file(wasm_url, compressed, runtime / 'Ashes2009Native.wasm', 'gzip')
        if mobile:
            mobile_wasm = runtime / 'Ashes2009Mobile.wasm'
            mobile_compressed = Path(temporary) / 'mobile-engine.gz'
            with mobile_wasm.open('rb') as src, mobile_compressed.open('wb') as dst:
                with gzip.GzipFile(filename='', mode='wb', fileobj=dst, mtime=0, compresslevel=6) as encoder:
                    shutil.copyfileobj(src, encoder, 1024 * 1024)
            add_file(f'/ashes/play/{build_id}/ashes2009/Ashes2009Mobile.wasm',
                     mobile_compressed, mobile_wasm, 'gzip')
        flush()
        if mobile:
            # Compile small modules on demand without making thousands of CDN
            # round trips. Their independent gzip streams share verified 4 MiB
            # transport packs, while the loader receives one decoded module.
            for code in sorted((runtime / 'code').glob('*.wasm')):
                compressed_code = Path(temporary) / 'code.gz'
                with code.open('rb') as src, compressed_code.open('wb') as dst:
                    with gzip.GzipFile(filename='', mode='wb', fileobj=dst, mtime=0, compresslevel=6) as encoder:
                        shutil.copyfileobj(src, encoder, 1024 * 1024)
                add_file(f'/ashes/play/{build_id}/ashes2009/code/{code.name}',
                         compressed_code, code, 'gzip', limit=4 * 1024 * 1024)
            flush()
    # Verify every new virtual file after reconstruction, including gzip and
    # slices whose first/last bytes share a pack with a different file.
    verified = []
    for url, entry in manifest['files'].items():
        if not url.startswith(f'/ashes/play/{build_id}/'):
            continue
        digest, size = hashlib.sha256(), 0
        decoder = zlib.decompressobj(31) if entry.get('encoding') == 'gzip' else None
        for s in entry['segments']:
            path = packs / Path(manifest['packs'][s['pack']]['url']).name
            with path.open('rb') as f:
                f.seek(s['offset']); data = f.read(s['length'])
            if len(data) != s['length']:
                raise ValueError('Truncated pack')
            data = decoder.decompress(data) if decoder else data
            digest.update(data); size += len(data)
        if decoder:
            data = decoder.flush(); digest.update(data); size += len(data)
            if not decoder.eof:
                raise ValueError('Truncated compressed engine')
        if digest.hexdigest() != entry['sha256'] or size != entry['size']:
            raise ValueError('Virtual file verification failed: ' + url)
        verified.append({'url': url, 'size': size, 'sha256': digest.hexdigest()})
    text = json.dumps(manifest, separators=(',', ':'))
    manifest_path.write_text(text)
    (game_out / 'play/sw.js').write_text('// Manifest ' + hashlib.sha256(text.encode()).hexdigest() + '\n' + (templates / 'sw.js').read_text())
    release_info = {'build': build_id, 'engineSha256': engine_sha,
                    'player': f'/ashes/play/{build_id}/ashes2009/'}
    if mobile:
        release_info['mobilePlayer'] = f'/ashes/play/{build_id}/ashes2009/mobile.html'
        release_info['mobile'] = {'primaryBytes': (runtime / 'Ashes2009Mobile.wasm').stat().st_size,
                                  'codeModules': len(list((runtime / 'code').glob('*.wasm'))),
                                  'functionsPreserved': mobile['functionsPreserved']}
    (game_out / 'release.json').write_text(json.dumps(release_info, indent=2))
    # A stable 200 page selects the current variant. Cached HTTP redirects
    # previously stranded returning visitors on an older immutable engine.
    (game_out / 'play/index.html').write_text((templates / 'launch.html').read_text())
    (game_out / 'CREDITS.txt').write_text('Ashes Cricket 2009 © Codemasters / Transmission Games.\nIndependent browser port. Original game materials retain their ownership.\n\nUpstream runtime notices:\n\n' + (recomp / 'kit/NOTICE').read_text() + '\n' + (recomp / 'kit/LICENSE').read_text())
    headers = out / '_headers'
    h = headers.read_text()
    if '/ashes/play/*' not in h:
        h += '\n/ashes/play/*\n  Cross-Origin-Opener-Policy: same-origin\n  Cross-Origin-Embedder-Policy: require-corp\n  Cross-Origin-Resource-Policy: same-origin\n  Cache-Control: no-cache\n/ashes/packs/*\n  Cache-Control: public, max-age=31536000, immutable\n/ashes/pack-manifest.json\n  Cache-Control: no-cache\n/ashes/release.json\n  Cache-Control: no-cache\n'
    # `/ashes/play` and `/ashes/play/` are the only two addresses that are meant to move: they
    # redirect to whichever build is current, and the Android app's Ashes tile opens the second
    # one. A browser that cached the redirect keeps following it to the PREVIOUS engine, which is
    # how a published improvement can go unseen. The versioned target it names is immutable, so
    # there is nothing to gain by caching the hop itself.
    if '\n/ashes/play\n' not in h:
        h += '\n/ashes/play\n  Cache-Control: no-store\n/ashes/play/\n  Cache-Control: no-store\n'
    headers.write_text(h)
    redirects = out / '_redirects'
    lines = [v for v in redirects.read_text().splitlines()
             if not v.startswith(('/ashes/play ', '/ashes/play/ '))]
    # Retire the mobile URL observed in a real iPhone process crash. Existing
    # Home Screen installations can otherwise remain pinned to that engine.
    retired_mobile = '/ashes/play/89d6c029b3d1/ashes2009/mobile'
    lines = [v for v in lines if not v.startswith((retired_mobile + ' ', retired_mobile + '.html '))]
    lines.extend(f'{path} /ashes/play/ 302' for path in (retired_mobile, retired_mobile + '.html'))
    redirects.write_text('\n'.join(lines) + '\n')
    card = (templates / 'home-card.html').read_text().strip()
    for name in ('index.html', 'home/index.html'):
        home = out / name
        if home.is_file():
            value = home.read_text()
            if 'class="row ashes-native-bio"' in value:
                # The baseline already carries a card from an earlier release. Refresh its wording
                # instead of leaving whatever it said then, which is how the home page kept telling
                # phone visitors the game was for Chrome on a computer.
                import re as _re
                updated = _re.sub(r'<a class="row ashes-native-bio".*?</a>', lambda m: card,
                                  value, count=1, flags=_re.S)
                if updated != value:
                    home.write_text(updated)
                continue
            if 'class="row ashes-native-bio"' not in value:
                marker = '<section class="boardcard"'
                if marker not in value:
                    if name == 'home/index.html':
                        continue
                    raise ValueError('Reviewed game-board insertion point missing in ' + name)
                home.write_text(value.replace(marker, card + marker, 1))
    report = {'build': build_id, 'engineSha256': engine_sha, 'verifiedFiles': verified,
              'packs': len(manifest['packs']), 'maximumPackBytes': max(x['size'] for x in manifest['packs']),
              'output': str(out), 'published': False}
    (game_out / 'pack-verification.json').write_text(json.dumps(report, indent=2))
    print(json.dumps({k: v for k, v in report.items() if k != 'verifiedFiles'}, indent=2))


if __name__ == '__main__':
    main()
