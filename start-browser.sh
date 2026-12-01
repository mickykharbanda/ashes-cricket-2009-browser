#!/bin/bash
# Run the translated browser build with automatically hosted local game files.
set -euo pipefail
ASHES_ROOT="$(cd -- "$(dirname -- "$0")" && pwd)"
cd "$ASHES_ROOT"
ASHES_PORT="${ASHES_PORT:-8051}"
ASHES_DEFAULT_PYTHON="$HOME/.cache/ashes-browser/build-venv/bin/python"
if [[ ! -x "$ASHES_DEFAULT_PYTHON" ]]; then
  ASHES_DEFAULT_PYTHON="$ASHES_ROOT/.venv-native/bin/python"
fi
ASHES_PYTHON="${ASHES_PYTHON:-$ASHES_DEFAULT_PYTHON}"
ASHES_WEB_BUILD="$ASHES_ROOT/build/web/recomp"
ASHES_PLAYER_DIR="${ASHES_PLAYER_DIR:-$HOME/.cache/ashes-browser/player}"
ASHES_REBUILD=0
case "${1:-}" in
  --build) ASHES_REBUILD=1 ;;
  --help|-h)
    echo 'Usage: ./start-browser.sh [--build]'
    echo 'Serves the translated game at http://localhost:8051/ashes2009/'
    echo 'Set ASHES_PORT to choose another local port; Ctrl-C stops the server.'
    exit 0 ;;
  '') ;;
  *) echo "Unknown option: $1" >&2; exit 2 ;;
esac
if [[ ! -x "$ASHES_PYTHON" ]]; then
  echo "Missing build environment: $ASHES_PYTHON" >&2
  exit 1
fi
export PATH="$(dirname -- "$ASHES_PYTHON"):$PATH"
# Keep interpreter caches off Desktop/iCloud so an offloaded .pyc cannot stall a build.
export PYTHONPYCACHEPREFIX="${PYTHONPYCACHEPREFIX:-$HOME/.cache/ashes-browser/python-cache}"
if [[ "$ASHES_REBUILD" == 1 || ! -s "$ASHES_WEB_BUILD/Ashes2009Native.wasm" ||
      ! -s "$ASHES_WEB_BUILD/Ashes2009Native.js" || ! -s "$ASHES_WEB_BUILD/Ashes2009Native.data" ||
      ! -f "$ASHES_WEB_BUILD/Ashes2009Native.wasm.tail.json" ]]; then
  ASHES_SDK="${EMSDK:-$HOME/.cache/ashes-browser/emsdk-main}"
  if [[ ! -f "$ASHES_SDK/emsdk_env.sh" ]]; then
    echo "Missing Emscripten SDK: $ASHES_SDK/emsdk_env.sh" >&2
    exit 1
  fi
  source "$ASHES_SDK/emsdk_env.sh"
  "$ASHES_PYTHON" tools/build.py --target web --jobs "${ASHES_BUILD_JOBS:-4}" --large-source-memoryssa
fi
"$ASHES_PYTHON" kit/tools/recomp/finish_wasm.py --wasm "$ASHES_WEB_BUILD/Ashes2009Native.wasm"
"$ASHES_PYTHON" tools/prepare_web_inputs.py
echo "Open Chrome at http://localhost:$ASHES_PORT/ashes2009/ and choose Start game."
exec "$ASHES_PYTHON" kit/tools/web_launcher.py \
  --game-dir "$ASHES_ROOT" --out "$ASHES_PLAYER_DIR" \
  --web-build "ashes2009=$ASHES_WEB_BUILD" \
  --asset-dir "ashes2009=$ASHES_ROOT/original/web-game" --serve "$ASHES_PORT"
