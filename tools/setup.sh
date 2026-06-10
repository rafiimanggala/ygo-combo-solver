#!/usr/bin/env bash
# Fetch + build all external dependencies for ygo-combo-solver (macOS / arm64).
#
#   1. ygopro-core (the rules engine)  -> built into libocgcore.dylib
#   2. CardScripts (per-card Lua)       -> runtime script source
#   3. BabelCDB (cards.cdb)             -> card metadata
#
# Requires: git, homebrew, a C++17 compiler (Xcode CLT). Installs lua@5.4 via brew.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
VENDOR="$ROOT/vendor"
mkdir -p "$VENDOR"

echo "== installing build deps (lua@5.4) =="
brew list lua@5.4 >/dev/null 2>&1 || brew install lua@5.4

echo "== cloning engine + data (shallow) =="
[ -d "$VENDOR/ygopro-core" ] || git clone --depth 1 https://github.com/edo9300/ygopro-core.git "$VENDOR/ygopro-core"
[ -d "$VENDOR/CardScripts" ] || git clone --depth 1 https://github.com/ProjectIgnis/CardScripts.git "$VENDOR/CardScripts"
[ -d "$VENDOR/BabelCDB" ]    || git clone --depth 1 https://github.com/ProjectIgnis/BabelCDB.git "$VENDOR/BabelCDB"

echo "== fetching bundled Lua submodule =="
( cd "$VENDOR/ygopro-core" && git submodule update --init --depth 1 lua/src )

echo "== building libocgcore.dylib =="
cp "$ROOT/tools/build-ocgcore.sh" "$VENDOR/ygopro-core/build-manual.sh" 2>/dev/null || true
bash "$VENDOR/ygopro-core/build-manual.sh"

echo "== generating constants =="
python3 "$ROOT/tools/gen_constants.py"

echo "== DONE. Run: python tests/test_smoke.py =="
