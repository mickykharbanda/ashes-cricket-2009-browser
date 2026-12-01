# Ashes Cricket 2009 website shell

This is the actual native browser port's public shell. It is separate from the older stadium recreation in `hosting/ashes/` and from the engine being optimized in `../ashes-recomp`.

- `player.html`: Ashes instructions, fullscreen, Start/Stop session ownership.
- `index.html`: landing page using the existing Cricket 07 site styles.
- `sw.js`: verified 20 MiB packs, byte ranges and incremental engine decompression.
- `tools/build_ashes_native.py`: adds a versioned release to a preserved full-site snapshot. Seeds only `host.display/performance_overlay=0`, preserving other profile settings and saves.

The initial release uses the full-match-tested engine `c508e1c105678ea7705ab12f5f43c8c72e0a9079753966b09db59102f68c9634`, archived at `/Users/micky/.cache/ashes-browser/completed-match-engine-c508e1c1`.

Published at https://games.mickykharbanda.com/ashes/ (Pages deployment `0e57011d`). The existing board request is ID 44, linked as a beta with its votes preserved.

The first publication is staged at `/Users/micky/.cache/ashes-browser/site-release`. Its `ashes/pack-verification.json` records reconstructed original file hashes.

Build with an explicit reviewed runtime and complete site baseline. For future releases, use the latest complete public release as `--base` so existing immutable build URLs and packs remain available. The output directory must be a completed prior build or absent; do not resume a partially copied baseline.

```
python3 tools/build_ashes_native.py --runtime /path/to/verified/runtime --base /path/to/latest/full/site --out /path/to/new/site
node --test tools/ashes-stream.test.cjs
bash tools/predeploy.sh /path/to/new/site
```

Deploy from the game-room-public checkout so Pages Functions and existing bindings are included. Use Wrangler 4.157.0. Verify the published game in Chrome, not only the landing page. Engine optimization and phone support require their own gameplay verification.
