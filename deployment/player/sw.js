'use strict';
// Sized virtual files backed by verified immutable Pages-sized objects.
const CACHE = 'micky-ashes-native-packs-v1';
const pending = new Map(), memory = new Map();
let manifest, memoryBytes = 0;
self.addEventListener('install', e => e.waitUntil(self.skipWaiting()));
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
function remember(url, data) {
  while (memoryBytes + data.byteLength > 40 * 1024 * 1024 && memory.size) {
    const key = memory.keys().next().value;
    memoryBytes -= memory.get(key).byteLength;
    memory.delete(key);
  }
  memory.set(url, data);
  memoryBytes += data.byteLength;
  return data;
}
async function catalog() {
  if (!manifest) manifest = fetch('/ashes/pack-manifest.json', {cache:'no-cache'})
    .then(r => { if (!r.ok) throw Error('Game manifest unavailable'); return r.json(); })
    .catch(error => { manifest = null; throw error; });
  return manifest;
}
async function pack(info) {
  const url = new URL(info.url, self.location.origin).href;
  if (memory.has(url)) {
    const data = memory.get(url);
    memory.delete(url); memory.set(url, data);
    return data;
  }
  if (pending.has(url)) return pending.get(url);
  const task = (async () => {
    const cache = await caches.open(CACHE);
    const cached = await cache.match(url);
    if (cached) return remember(url, new Uint8Array(await cached.arrayBuffer()));
    const response = await fetch(url);
    if (!response.ok) throw Error('Game download failed');
    const data = await response.arrayBuffer();
    const sha = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', data)),
      b => b.toString(16).padStart(2, '0')).join('');
    if (data.byteLength !== info.size || sha !== info.sha256)
      throw Error('Game download integrity check failed');
    try { await cache.put(url, new Response(data)); } catch {}
    return remember(url, new Uint8Array(data));
  })();
  pending.set(url, task);
  try { return await task; } finally { pending.delete(url); }
}
function segmentsStream(segments, packs) {
  let index = 0;
  return new ReadableStream({async pull(controller) {
    if (index >= segments.length) { controller.close(); return; }
    const s = segments[index++];
    try {
      const bytes = await pack(packs[s.pack]);
      controller.enqueue(bytes.slice(s.offset, s.offset + s.length));
    } catch (error) { controller.error(error); }
  }});
}
// Gzipped engines decode incrementally into WebAssembly.compileStreaming.
// Game archives remain raw, so seeking does not download preceding packs.
function decodedRange(entry, packs, start, end) {
  const reader = segmentsStream(entry.segments, packs)
    .pipeThrough(new DecompressionStream('gzip')).getReader();
  let position = 0;
  return new ReadableStream({
    async pull(controller) {
      try {
        while (true) {
          const {done, value} = await reader.read();
          if (done) {
            if (position <= end) throw Error('Truncated engine download');
            controller.close(); return;
          }
          const before = position;
          position += value.byteLength;
          if (position <= start) continue;
          const lo = Math.max(0, start - before);
          const hi = Math.min(value.byteLength, end + 1 - before);
          if (hi > lo) controller.enqueue(value.slice(lo, hi));
          if (position > end) { controller.close(); await reader.cancel(); }
          return;
        }
      } catch (error) { controller.error(error); }
    },
    cancel(reason) { return reader.cancel(reason); }
  });
}
async function virtual(request, entry, packs) {
  let start = 0, end = entry.size - 1, status = 200;
  const headers = new Headers({'Content-Type':entry.type || 'application/octet-stream',
    'Accept-Ranges':'bytes', 'Cross-Origin-Resource-Policy':'same-origin',
    'Cache-Control':'no-cache'});
  const range = request.headers.get('Range');
  if (range) {
    const m = /^bytes=(\d*)-(\d*)$/.exec(range);
    if (!m || (!m[1] && !m[2]))
      return new Response(null, {status:416, headers:{'Content-Range':`bytes */${entry.size}`}});
    if (!m[1]) start = Math.max(0, entry.size - Number(m[2]));
    else { start = Number(m[1]); if (m[2]) end = Math.min(end, Number(m[2])); }
    if (!Number.isSafeInteger(start) || !Number.isSafeInteger(end) || start > end || start >= entry.size)
      return new Response(null, {status:416, headers:{'Content-Range':`bytes */${entry.size}`}});
    status = 206;
    headers.set('Content-Range', `bytes ${start}-${end}/${entry.size}`);
  }
  headers.set('Content-Length', String(Math.max(0, end - start + 1)));
  if (request.method === 'HEAD') return new Response(null, {status, headers});
  if (entry.encoding === 'gzip')
    return new Response(decodedRange(entry, packs, start, end), {status, headers});
  let position = 0;
  const selected = [];
  for (const s of entry.segments) {
    const next = position + s.length;
    if (start < next && end >= position) selected.push({pack:s.pack,
      offset:s.offset + Math.max(0, start - position),
      length:Math.min(next, end + 1) - Math.max(position, start)});
    position = next;
  }
  return new Response(segmentsStream(selected, packs), {status, headers});
}
self.addEventListener('fetch', event => {
  const request = event.request, url = new URL(request.url);
  if (url.origin !== self.location.origin || !['GET','HEAD'].includes(request.method) ||
      !url.pathname.startsWith('/ashes/play/')) return;
  event.respondWith((async () => {
    const data = await catalog();
    // FetchFS can join its base and a leading-slash filename with two slashes.
    const entry = data.files[url.pathname.replace(/\/{2,}/g, '/')];
    return entry ? virtual(request, entry, data.packs) : fetch(request);
  })().catch(() => new Response('Game files could not load. Reload to retry.', {status:503})));
});
