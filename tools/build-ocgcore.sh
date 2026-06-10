#!/usr/bin/env bash
# Manual build of ocgcore (edo9300/ygopro-core) as a shared library on macOS arm64.
#
# Why manual instead of meson: upstream meson.build expects an external lua-5.4 that
# was itself compiled as C++ (so Lua errors propagate as C++ exceptions instead of
# longjmp, which is required for safe unwinding through ocgcore's C++ stack frames).
# Homebrew ships Lua compiled as C — linking it produces C++/C linkage mismatches and,
# worse, longjmp-over-destructor UB at runtime. So we build the bundled Lua submodule
# as C++ exactly per ygopro-core's premake recipe, then build ocgcore against it.
#
# Build settings are mirrored from premake5.lua / lua/premake5.lua.
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$(pwd)"
OUT="$ROOT/build-manual"
CXX="${CXX:-clang++}"
JOBS="$(sysctl -n hw.ncpu)"
STD="-std=c++17"
OPT="-O2 -DNDEBUG -fPIC"

rm -rf "$OUT"
mkdir -p "$OUT/lua" "$OUT/ocg"

# ---- Lua (compiled as C++) -------------------------------------------------
# Excluded per lua/premake5.lua removefiles (sandboxing) + entrypoint/test files.
LUA_EXCLUDE="lbitlib lcorolib ldblib linit loadlib loslib ltests lua luac lutf8lib onelua"
echo ">> Building Lua 5.4 (as C++)..."
n=0
for f in lua/src/*.c; do
  base="$(basename "$f" .c)"
  skip=0
  for ex in $LUA_EXCLUDE; do [ "$base" = "$ex" ] && skip=1 && break; done
  [ "$skip" = 1 ] && continue
  obj="$OUT/lua/$base.o"
  "$CXX" -x c++ $STD $OPT -I lua/src -I lua \
    -include "$ROOT/lua/luaconf-customize.h" \
    -c "$f" -o "$obj" &
  n=$((n+1)); [ $((n % 4)) -eq 0 ] && wait   # batch (bash 3.2 has no `wait -n`)
done
wait
ar rcs "$OUT/liblua_cpp.a" "$OUT"/lua/*.o
echo ">> liblua_cpp.a built ($(ls -1 "$OUT"/lua/*.o | wc -l | tr -d ' ') objects)"

# ---- ocgcore ---------------------------------------------------------------
echo ">> Building ocgcore..."
COMMON="$STD $OPT -fno-rtti -fvisibility=hidden -DOCGCORE_EXPORT_FUNCTIONS -I lua/src -I . -Wno-unused-parameter"
n=0
for f in *.cpp RNG/*.cpp; do
  [ -e "$f" ] || continue
  base="$(basename "$f" .cpp)"
  obj="$OUT/ocg/$base.o"
  extra=""
  # macOS: processor_visit.cpp must be built without exceptions (premake filter).
  [ "$base" = "processor_visit" ] && extra="-fno-exceptions"
  "$CXX" $COMMON $extra -c "$f" -o "$obj" &
  # Big template-heavy TUs: keep parallelism low to avoid OOM on a 16GB box.
  n=$((n+1)); [ $((n % 2)) -eq 0 ] && wait
done
wait

echo ">> Linking libocgcore.dylib..."
"$CXX" -dynamiclib $STD -o "$OUT/libocgcore.dylib" \
  "$OUT"/ocg/*.o "$OUT/liblua_cpp.a" \
  -install_name "@rpath/libocgcore.dylib"

echo ">> DONE: $OUT/libocgcore.dylib"
file "$OUT/libocgcore.dylib"
nm -gU "$OUT/libocgcore.dylib" | grep -c OCG_ | xargs echo "exported OCG_ symbols:"
