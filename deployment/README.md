# Hosted Ashes integration

This is the authored website wrapper and packaging script used by the shared game-room site. The original game, compiled engine, generated C and all packed assets are excluded.

`player/player.html` supplies fullscreen, automatic loading and the Ashes control instructions. `player/sw.js` handles validated range streaming and browser caching. `build_ashes_native.py` is copied from the shared game-room source and is run there with a reviewed complete site as `--base`, a verified frozen runtime as `--runtime`, and a new staging folder as `--out`. It depends on that site's helper tools; it is not a standalone game distribution.

The published engine is identified by `/ashes/release.json`. Source changes alone do not establish a successful browser build, working BGM, commentary or a completed match. Keep those checks separate when optimizing the runtime.

The mobile shell bounds GPU pixel density and measures the untransformed canvas layout. A versioned mobile URL observed in an iPhone process crash redirects through the stable launcher. These changes reached menus and match setup in headless Chrome at device scale factor 3; physical iPhone crash resolution is not yet verified.

The toolkit patch also contains opt-in shared entry adapters. The generated main-image address index was compared against the prior engine: 242,068 entries with none missing or added. The nested-hook and two-thread execution regression passes. The full optimized engine build and match checks remain required before promoting that engine.
