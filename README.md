# Ashes Cricket 2009 browser port

Source and tooling for the original game running through recomp-kit in Chrome.

[Play the published browser version](https://games.mickykharbanda.com/ashes/play/).

The published sound-effects release boots automatically, streams its game files, has fullscreen and on-screen controls, and has reached actual batting in a five-over match in Chrome. Background music and commentary streaming are being verified separately. Android packaging is tracked separately from browser verification.

## Contents

- `game.toml`, `globals.toml`: game profile and translation settings.
- `tools/`: analysis preparation, translation, build and diagnostic helpers.
- `native-inputs/`: address-root metadata and audited callback provenance.
- `patches/recomp-kit-ashes.patch`: authored runtime/translator/player changes against recomp-kit commit `560a8a8d4454c91e2dca06987071b4712dfdb5df`.
- `NATIVE-PORT.md`: investigation notes and the limits of individual tests.

Original executables, DLLs, assets, memory dumps, Ghidra exports, generated game C, compiled engines, saves and signing keys are private local inputs and are excluded.

## Build

1. Clone [recomp-kit](https://github.com/austynoconnor/recomp-kit) into `kit/` and check out the commit above.
2. Apply `patches/recomp-kit-ashes.patch` to that clean checkout. Follow its setup documentation for the compiler/toolchain.
3. Supply the matching local game installation and analysis inputs described in `NATIVE-PORT.md`. Generate the excluded startup-page input from your local run using the capture tools.
4. Run `python tools/build.py --target web`; use `--target smoke` for the native diagnostic host.

Run the relevant toolkit suites with `python kit/tools/test.py --game-dir "$PWD" --native --native-suite dx_tests`. Browser playback and a real match remain separate checks from compilation or native tests.

See `LICENSE` and `NOTICE` for upstream implementation attribution. Original game materials retain their ownership.
