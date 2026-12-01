# Hosted Ashes integration

This is the authored website wrapper and packaging script used by the shared game-room site. The original game, compiled engine, generated C and all packed assets are excluded.

`player/player.html` supplies fullscreen, automatic loading and the Ashes control instructions. `player/sw.js` handles validated range streaming and browser caching. `build_ashes_native.py` is copied from the shared game-room source and is run there with a reviewed complete site as `--base`, a verified frozen runtime as `--runtime`, and a new staging folder as `--out`. It depends on that site's helper tools; it is not a standalone game distribution.

The published engine is identified by `/ashes/release.json`. Source changes alone do not establish a successful browser build, working BGM, commentary or a completed match. Keep those checks separate when optimizing the runtime.
