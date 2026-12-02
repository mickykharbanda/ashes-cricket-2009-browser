#!/usr/bin/env python3
"""Freeze a dual desktop/mobile runtime without altering the desktop engine."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import shutil


ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for data in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            value.update(data)
    return value.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--split', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--refresh-shell', action='store_true',
                        help='Refresh UI/loader files after verifying an existing frozen engine')
    args = parser.parse_args()
    report = json.loads((args.split / 'split-report.json').read_text())
    if digest(args.source / 'Ashes2009Native.wasm') != report['originalSha256']:
        raise ValueError('Split code and desktop runtime do not match')
    if args.out.exists():
        if not args.refresh_shell:
            raise ValueError('Output exists; use --refresh-shell for the same verified engine')
        for name in ('Ashes2009Native.js', 'Ashes2009Native.wasm', 'Ashes2009Native.data'):
            if digest(args.source / name) != digest(args.out / name):
                raise ValueError('Existing frozen engine differs: ' + name)
    else:
        shutil.copytree(args.source, args.out)
    code = args.out / 'code'
    code.mkdir(exist_ok=True)
    files = []
    for item in report['modules']:
        source = args.split / item['file']
        if digest(source) != item['sha256']:
            raise ValueError('Split module does not match its build report')
        destination = args.out / 'Ashes2009Mobile.wasm' if source.name == 'primary.wasm' else code / source.name
        if not destination.exists():
            shutil.copy2(source, destination)
        elif digest(destination) != item['sha256']:
            raise ValueError('Existing frozen module differs: ' + item['file'])
        files.append({'file': destination.relative_to(args.out).as_posix(),
                      'bytes': destination.stat().st_size, 'sha256': item['sha256']})
    source = (args.out / 'Ashes2009Native.js').read_text()
    if source.count('"Ashes2009Native.wasm"') != 1 or source.count('var pthreadPoolSize=8;') != 1:
        raise ValueError('The reviewed Emscripten bootstrap changed')
    source = source.replace('"Ashes2009Native.wasm"', '"Ashes2009Mobile.wasm"')
    source = source.replace('var pthreadPoolSize=8;', 'var pthreadPoolSize=2;')
    # SDL queries this layout size every frame. CSS presentation transforms must
    # not feed their enlarged bounding box back into the GPU drawable size.
    # Pointer coordinates still use the real transformed bounding rectangle.
    measure = 'target=findEventTarget(target);if(!target)return-4;var rect=getBoundingClientRect(target);(growMemViews(),HEAPF64)[width>>>3>>>0]=rect.width;'
    if source.count(measure) != 1:
        raise ValueError('The reviewed Emscripten canvas measurement changed')
    source = source.replace(measure, measure.replace('var rect=getBoundingClientRect(target);',
        'var rect=target===Module["canvas"]?{width:target.clientWidth,height:target.clientHeight}:getBoundingClientRect(target);'))
    # Bound phone GPU buffers independently of the high-DPI control overlay.
    # DPR 3 plus a presentation transform can otherwise allocate several
    # times the screen's pixels before the game has drawn its first frame.
    dpi = 'function _emscripten_get_device_pixel_ratio(){if(ENVIRONMENT_IS_PTHREAD)return proxyToMainThread(7,0,1);return devicePixelRatio}'
    if source.count(dpi) != 1:
        raise ValueError('The reviewed Emscripten pixel-ratio query changed')
    source = source.replace(dpi, dpi.replace('return devicePixelRatio}',
        'return Math.min(devicePixelRatio,1.5,Math.sqrt(921600/Math.max(1,innerWidth*innerHeight)))}'))
    loader = (ROOT / 'kit/web/player/split-loader.js').read_text()
    bootstrap = '''
;RecompSplitLoader.install({base: new URL('code/',
  typeof document !== 'undefined' ? document.currentScript.src : self.location.href).href});
'''
    mobile = args.out / 'Ashes2009Mobile.js'
    mobile.write_text(loader + bootstrap + source)
    files.append({'file': mobile.name, 'bytes': mobile.stat().st_size, 'sha256': digest(mobile)})
    touch = args.out / 'touch-controls.js'
    shutil.copy2(ROOT / 'kit/web/player/touch-controls.js', touch)
    files.append({'file': touch.name, 'bytes': touch.stat().st_size, 'sha256': digest(touch)})
    runtime = args.out / 'runtime.html'
    text = (args.source / 'runtime.html').read_text()
    needle = 'script.src = "@APP@.js";'
    if needle not in text:
        needle = 'script.src = "Ashes2009Native.js";'
    if needle not in text:
        raise ValueError('The runtime bootstrap changed')
    text = text.replace(needle, '''const split = new URLSearchParams(location.search).get('engine') === 'split'
    || (matchMedia('(pointer:coarse)').matches
        && new URLSearchParams(location.search).get('engine') !== 'desktop');
  script.src = split ? 'Ashes2009Mobile.js' : 'Ashes2009Native.js';''')
    runtime.write_text(text)
    # Phones use a top-level game document, avoiding an extra iframe lifecycle
    # and giving touch/audio activation to the same document as the canvas.
    standalone = text.replace(
        '  if (window.parent === window) throw new Error("Open the player page and choose Start game.");', '')
    path_step = '  if (parts.length && parts[parts.length - 1].includes(".")) parts.pop();'
    if path_step not in standalone:
        raise ValueError('The mobile game-id resolver changed')
    standalone = standalone.replace(path_step, path_step +
                                   '\n  if (parts[parts.length - 1] === "mobile") parts.pop();', 1)
    standalone = standalone.replace(
        "script.src = split ? 'Ashes2009Mobile.js' : 'Ashes2009Native.js';",
        "script.src = 'Ashes2009Mobile.js';")
    standalone = standalone.replace('</head>', '''<link rel="manifest" href="/ashes/manifest.json">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="Ashes Cricket 2009">
<link rel="apple-touch-icon" href="/ashes/apple-touch-icon.png">
<style>
#mobile-intro{position:fixed;z-index:12000;left:50%;top:50%;transform:translate(-50%,-50%);
width:min(88vw,460px);padding:28px;box-sizing:border-box;background:#102419;color:#effaf2;
border:1px solid #416950;border-radius:16px;font:16px/1.5 system-ui}
#mobile-intro h1{font-size:24px;margin:0 0 12px}#mobile-intro p{color:#b1c8b8}
#mobile-start{padding:12px 22px;border:0;border-radius:9px;background:#34b866;color:#07160c;font:700 16px system-ui}
#mobile-back{position:fixed;left:max(12px,env(safe-area-inset-left));top:max(12px,env(safe-area-inset-top));
z-index:11000;background:#102419cc;color:#effaf2;padding:10px 14px;border-radius:9px;text-decoration:none;font:14px system-ui}
#mobile-intro[hidden]{display:none}#mobile-intro small{display:block;margin-top:16px;color:#91ad9a}
#fs{left:100px;right:auto;width:auto;min-width:118px;height:42px;padding:8px 12px;display:flex;align-items:center;gap:7px;z-index:11000;font:13px system-ui}
#fs svg{width:18px;height:18px}#mobile-fs-help{position:fixed;z-index:15000;inset:0;background:#000b;display:grid;place-items:center;padding:20px}
#mobile-fs-help[hidden]{display:none}#mobile-fs-help>div{max-width:420px;background:#102419;color:#effaf2;border:1px solid #416950;border-radius:16px;padding:24px;font:16px/1.5 system-ui}
#mobile-fs-help button{padding:10px 18px;border:0;border-radius:8px;background:#34b866;color:#07160c;font:700 14px system-ui}
</style></head>''')
    standalone = standalone.replace('<body>', '''<body>
<a id="mobile-back" href="/ashes/">← Back</a>
<section id="mobile-intro"><h1>Ashes Cricket 2009</h1>
<p>The original game, with touch controls. Game files load automatically as you play.</p>
<button id="mobile-start" type="button">Start game</button>
<p id="mobile-message" role="status"></p>
<small>Turn your phone sideways. For fullscreen on iPhone, use Share → Add to Home Screen.</small></section>
<section id="mobile-fs-help" role="dialog" aria-modal="true" aria-labelledby="mobile-fs-title" hidden><div>
<h2 id="mobile-fs-title">Fullscreen on iPhone</h2><p id="mobile-fs-copy">Tap Share in Safari, then Add to Home Screen. Open the Ashes icon and turn your phone sideways.</p>
<button id="mobile-fs-close" type="button">Continue playing</button></div></section>''')
    standalone = standalone.replace('<svg viewBox="0 0 24 24"',
                                    '<span id="mobile-fs-label">Fullscreen</span><svg viewBox="0 0 24 24"', 1)
    standalone = standalone.replace('  const request = stage.requestFullscreen || stage.webkitRequestFullscreen;',
                                    '  const fullRoot = document.documentElement;\n'
                                    '  const enabled = document.fullscreenEnabled || document.webkitFullscreenEnabled;\n'
                                    '  const request = enabled && (fullRoot.requestFullscreen || fullRoot.webkitRequestFullscreen);')
    standalone = standalone.replace('  if (!request) { button.hidden = true; return; }',
                                    '  if (!request) { button.hidden = false; button.onclick = showMobileFullscreenHelp; return; }')
    standalone = standalone.replace('request.call(stage, { navigationUI: "hide" })',
                                    'request.call(fullRoot, { navigationUI: "hide" })')
    standalone = standalone.replace('    const done = Promise.resolve(request.call(fullRoot, { navigationUI: "hide" }));',
                                    '    let done;\n'
                                    '    try { done = Promise.resolve(request.call(fullRoot, { navigationUI: "hide" })); }\n'
                                    '    catch { showMobileFullscreenHelp(); return Promise.resolve(); }')
    standalone = standalone.replace('return done.catch(() => {});',
                                    'return done.catch(() => showMobileFullscreenHelp());', 1)
    original_start = 'start().catch((e) => status(e.message, true));'
    if original_start not in standalone:
        raise ValueError('The standalone runtime start contract changed')
    standalone = standalone.replace(original_start, '''async function prepareMobileWorker() {
  status('Preparing game files…');
  const registration = await navigator.serviceWorker.register('/ashes/play/sw.js',
    {scope:'/ashes/play/', updateViaCache:'none'});
  const next = registration.installing || registration.waiting;
  if (next && next.state !== 'activated') await new Promise((resolve, reject) => {
    const changed = () => {
      if (next.state === 'activated' || next.state === 'redundant') {
        next.removeEventListener('statechange', changed);
        next.state === 'activated' ? resolve() : reject(new Error('Game update failed. Try again.'));
      }
    };
    next.addEventListener('statechange', changed); changed();
  });
  await navigator.serviceWorker.ready;
  if (navigator.serviceWorker.controller !== registration.active) await new Promise(resolve => {
    const changed = () => {
      if (navigator.serviceWorker.controller === registration.active) {
        navigator.serviceWorker.removeEventListener('controllerchange', changed); resolve();
      }
    };
    navigator.serviceWorker.addEventListener('controllerchange', changed); changed();
  });
}
function isHomeScreen() {
  return navigator.standalone === true || matchMedia('(display-mode: standalone)').matches
    || matchMedia('(display-mode: fullscreen)').matches;
}
function showMobileFullscreenHelp() {
  document.getElementById('mobile-fs-title').textContent = isHomeScreen() ? 'Already fullscreen' : 'Fullscreen on iPhone';
  document.getElementById('mobile-fs-copy').textContent = isHomeScreen()
    ? 'The game is already using the whole screen. Turn your phone sideways to play.'
    : 'Tap Share in Safari, then Add to Home Screen. Open the Ashes icon and turn your phone sideways.';
  document.getElementById('mobile-fs-help').hidden = false;
  document.getElementById('mobile-fs-close').focus();
}
document.getElementById('mobile-fs-close').onclick = () => {
  document.getElementById('mobile-fs-help').hidden = true; canvas.focus();
};
function enterMobileFullscreen() {
  const root = document.documentElement;
  const request = root.requestFullscreen || root.webkitRequestFullscreen;
  try {
    if (!isHomeScreen() && (document.fullscreenEnabled || document.webkitFullscreenEnabled) && request)
      Promise.resolve(request.call(root, {navigationUI:'hide'}))
        .then(() => screen.orientation?.lock?.('landscape')).catch(() => {});
  } catch {}
}
document.addEventListener('fullscreenchange', () => {
  document.getElementById('mobile-fs-label').textContent = document.fullscreenElement ? 'Exit fullscreen' : 'Fullscreen';
});
let releaseMobileSession;
window.addEventListener('pagehide', () => releaseMobileSession?.(), {once:true});
document.getElementById('mobile-start').addEventListener('click', async () => {
  // Use the original tap while its user activation is still live; a download
  // or service-worker update would otherwise consume that opportunity.
  enterMobileFullscreen();
  const button = document.getElementById('mobile-start');
  button.disabled = true;
  try {
    const run = async lock => {
      if (!lock) throw new Error('This game is already open in another tab.');
      document.getElementById('mobile-intro').hidden = true;
      await prepareMobileWorker();
      await start();
      await new Promise(resolve => {releaseMobileSession = resolve;});
    };
    if (!navigator.locks) throw new Error('Update your browser to run this game.');
    await navigator.locks.request('recomp-player-' + await gameId(), {ifAvailable:true}, run);
  } catch (error) {
    document.getElementById('mobile-intro').hidden = false;
    document.getElementById('mobile-message').textContent = error.message;
    button.disabled = false;
  }
});''')
    standalone = standalone.replace('a.href = "../";', 'a.href = "/ashes/";')
    standalone = standalone.replace('Back to the launcher', 'Back to Ashes')
    standalone = standalone.replace('  const streamed = await prepareGame(game);', '''  const streamed = await prepareGame(game);
  const storageRoot = await navigator.storage.getDirectory();
  const profileDir = await (await storageRoot.getDirectoryHandle(id, {create:true}))
    .getDirectoryHandle('profile', {create:true});
  const settingsFile = await (await profileDir).getFileHandle('mod-settings.json', {create:true});
  const previousSettings = await (await settingsFile.getFile()).text();
  const settings = previousSettings.trim() ? JSON.parse(previousSettings) : {};
  settings['host.display/performance_overlay'] = 0;
  const settingsWriter = await settingsFile.createWritable();
  await settingsWriter.write(JSON.stringify(settings));
  await settingsWriter.close();''')
    standalone = standalone.replace('@APP@', 'Ashes2009Native').replace('@TITLE@', 'Ashes Cricket 2009')
    # Mobile has one default presentation, with no fullscreen chooser/button.
    standalone = re.sub(r'<button id="fs"[^>]*>.*?</button>', '', standalone, flags=re.S)
    standalone = re.sub(r'\(function setupFullscreen\(\) \{.*?\n\}\)\(\);', '', standalone, flags=re.S)
    standalone = re.sub(r'<section id="mobile-fs-help"[^>]*>.*?</section>', '', standalone, flags=re.S)
    standalone = standalone.replace('<small>Turn your phone sideways. For fullscreen on iPhone, use Share → Add to Home Screen.</small>',
                                    '<small>Turn your phone sideways to play.</small>')
    begin = standalone.index('function isHomeScreen() {')
    end = standalone.index('let releaseMobileSession;', begin)
    standalone = standalone[:begin] + '''function enterMobileFullscreen() {
  const root = document.documentElement;
  const request = root.requestFullscreen || root.webkitRequestFullscreen;
  try {
    if (request && (document.fullscreenEnabled || document.webkitFullscreenEnabled))
      Promise.resolve(request.call(root, {navigationUI:'hide'}))
        .then(() => screen.orientation?.lock?.('landscape')).catch(() => {});
  } catch {}
}
// Ashes places its widescreen picture inside a 4:3 backbuffer. Undo both
// that padding and the host's aspect fit without resizing the render target.
// Controls stay in viewport coordinates; the complete widescreen picture is
// stretched to the available screen rather than cropping its sides.
let mobileGuestWidth = 1280, mobileGuestHeight = 960;
function fillMobilePicture() {
  const w = document.documentElement.clientWidth;
  const h = document.documentElement.clientHeight;
  if (!w || !h) return;
  const fit = Math.min(w / mobileGuestWidth, h / mobileGuestHeight);
  const pictureWidth = mobileGuestWidth * fit;
  const pictureHeight = Math.min(mobileGuestHeight * fit, pictureWidth * 9 / 16);
  canvas.style.transformOrigin = '50% 50%';
  canvas.style.transform = `scale(${w / pictureWidth},${h / pictureHeight})`;
}
window.addEventListener('message', event => {
  if (event.source !== window || event.origin !== location.origin || event.data?.type !== 'recomp-aspect') return;
  const {width, height} = event.data;
  if (!(Number.isFinite(width) && Number.isFinite(height) && width > 0 && height > 0)) return;
  mobileGuestWidth = width; mobileGuestHeight = height; fillMobilePicture();
});
window.addEventListener('resize', fillMobilePicture);
window.visualViewport?.addEventListener('resize', fillMobilePicture);
document.addEventListener('fullscreenchange', fillMobilePicture);
fillMobilePicture();
''' + standalone[end:]
    standalone = standalone.replace("    const run = async lock => {", '''    // Home Screen icons and old tabs always move to the latest mobile build
    // before allocating its memory. Offline starts retain their installed build.
    try {
      const releaseResponse = await fetch('/ashes/release.json', {cache:'no-store'});
      if (releaseResponse.ok) {
        const release = await releaseResponse.json();
        if (release.mobilePlayer) {
          const next = new URL(release.mobilePlayer, location.origin);
          const normalize = path => path.replace(/\\.html$/, '');
          if (next.origin === location.origin && next.pathname.startsWith('/ashes/play/')
              && normalize(next.pathname) !== normalize(location.pathname)) {
            next.search = location.search; location.replace(next.href); return;
          }
        }
      }
    } catch {}
    const run = async lock => {''')
    (args.out / 'mobile.html').write_text(standalone)
    files.append({'file': 'mobile.html', 'bytes': (args.out / 'mobile.html').stat().st_size,
                  'sha256': digest(args.out / 'mobile.html')})
    original_stamp = json.loads((args.source / 'Ashes2009Native.wasm.tail.json').read_text())
    metadata = {'version': 1, 'originalSha256': report['originalSha256'],
                'functionsPreserved': original_stamp['defined_functions'],
                'splitFunctionBodies': report['functionsPreserved'], 'files': files,
                'loading': 'Complete instruction bodies loaded on first use; shared memory and tables retained'}
    (args.out / 'mobile-split.json').write_text(json.dumps(metadata, indent=2) + '\n')
    print(json.dumps({'runtime': str(args.out), 'codeModules': len(report['modules'])-1,
                      'primaryBytes': (args.out / 'Ashes2009Mobile.wasm').stat().st_size}))


if __name__ == '__main__':
    main()
