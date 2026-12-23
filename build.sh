#!/usr/bin/env bash
# Feeding Frenzy for PS Vita: everything in one step, from your own copy of the game to the VPK and the data folder.
#
#   ./build.sh "/path/to/your Feeding Frenzy XBLA package"
#
#   ./build.sh --data-only "/path/to/the package"     only the data folder, for a VPK you downloaded (a few minutes, one small download)
#
# The result is in release/:
#   feedingfrenzy.vpk   install this on the Vita with VitaShell
#   feedingfrenzy/      copy this folder to ux0:data/ (made from your copy of the game: never share it)
#
# Needs Linux with git, cmake, ninja, python3 (numpy, Pillow, xxhash, lz4, zstandard), clang, zstd, curl and rsvg-convert.
# --data-only needs only python3 (numpy, Pillow, xxhash, lz4), a C compiler, curl and rsvg-convert.
# VitaSDK is installed to ~/vitasdk if $VITASDK points nowhere. A step that is done is not repeated: after an error, fix the
# cause and start the script again. FF_WORK: the work folder (default: work/ beside this script); JOBS: compile jobs.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
PORT="$HERE"; [ -d "$HERE/port" ] && PORT="$HERE/port"
DATA_ONLY=0; [ "${1:-}" = --data-only ] && { DATA_ONLY=1; shift; }
export FF_WORK="${FF_WORK:-$HERE/work}"; [ $DATA_ONLY = 0 ] || FF_WORK="$FF_WORK.data"
W="$FF_WORK"; GEN="$W.gen"; OUT="$HERE/release"; LOG="$W.logs"; JOBS="${JOBS:-$(nproc)}"
UPSTREAM="${FF_UPSTREAM:-https://github.com/ChanseyIsTheBest/feedingfrenzy-nx.git}"; BASE=e819f90a4a16b608d7912c89d7038b6568fc08a2
STB=31c1ad37456438565541f4919958214b6e762fb4  # nothings/stb, stb_dxt.h v1.12 (for the texture pack's compressor)
LJT=3.2.1  # libjpeg-turbo, built with NEON for the Vita
# the functions the port replaced after the translation was made: their callers go to the port's versions
REDIRECTS="8206F550 82072B98 820A5938 820A5C70 8223C818 82255F28 82256088 82257120 82294F50"
PKG="${1:-}"
say() { printf '\n== %s\n' "$*"; }
die() { printf '\nSTOP: %s\n' "$*" >&2; exit 1; }
again() { local i; for i in 1 2 3; do "$@" && return 0; echo "-- attempt $i failed: $*"; sleep $((i * 10)); done; return 1; }  # for downloads
mkdir -p "$LOG" "$OUT"
step() {  # step <name> <what> <command...>: once, with its output in a log file
  local name=$1 what=$2; shift 2
  [ -e "$LOG/$name.done" ] && { echo "   $what: done before"; return 0; }
  say "$what"
  { set -e; "$@"; } > "$LOG/$name.log" 2>&1 &  # in the background: only there the first error ends the step
  wait $! || { tail -25 "$LOG/$name.log" >&2; die "$what failed. The whole output: $LOG/$name.log"; }
  touch "$LOG/$name.done"
}

# --- tools ---------------------------------------------------------------------------------------------------------------
missing=""
tools="python3 curl rsvg-convert" modules="numpy PIL xxhash lz4"
[ $DATA_ONLY = 1 ] || { tools="$tools git cmake ninja clang zstd"; modules="$modules zstandard"; }
for t in $tools; do command -v "$t" > /dev/null || missing="$missing $t"; done
for m in $modules; do python3 -c "import $m" 2> /dev/null || missing="$missing python3-$m"; done
CC_HOST="$(command -v clang || command -v cc || command -v gcc || true)"; [ -n "$CC_HOST" ] || missing="$missing clang"
[ -z "$missing" ] || die "please install:$missing"
[ -e "$LOG/game.done" ] || [ -f "$PKG" ] || die "give the path of your Feeding Frenzy XBLA package: ./build.sh \"/path/to/the package\""
[ -z "$PKG" ] || PKG="$(realpath "$PKG")"
if [ $DATA_ONLY = 0 ]; then
export VITASDK="${VITASDK:-$HOME/vitasdk}" PATH="${VITASDK:-$HOME/vitasdk}/bin:$PATH"
get_vitasdk() { rm -rf "$W.vdpm"; again git clone -q https://github.com/vitasdk/vdpm "$W.vdpm" && cd "$W.vdpm" && ./bootstrap-vitasdk.sh && ./install-all.sh; }
command -v arm-vita-eabi-gcc > /dev/null || step vitasdk "VitaSDK (downloads about 1 GB)" get_vitasdk
for l in libkubridge_stub.a libSDL3.a libSceShaccCg_stub.a libSceShaccCgExt.a libtaihen_stub.a libvitashark.a libopus.a libz.a; do
  [ -f "$VITASDK/arm-vita-eabi/lib/$l" ] || die "$l is missing in VitaSDK: run install-all.sh of https://github.com/vitasdk/vdpm"
done
fi

# --- sources -------------------------------------------------------------------------------------------------------------
get_sources() {
  # (no tags: the SDK's version check would take the game's for its own)
  rm -rf "$W" && again git clone -q --no-tags "$UPSTREAM" "$W" && cd "$W" && git config core.autocrlf false && git checkout -q -b vita "$BASE"
  git apply --whitespace=nowarn "$PORT/ff1vita.patch"
  git add -A  # (the state of the sources the step "the release switches" goes back to)
  # The translation is made from the sources as they were when the port's translated code was last made (2026-12-22):
  # the port's later changes are hand-written replacements that need no new translation.
  rm -rf "$GEN" && git clone -q --no-tags "$W" "$GEN" && cd "$GEN" && git checkout -q "$BASE"
  git apply --whitespace=nowarn "$PORT/codegen_state.patch"
}
get_thirdparty() {
  cd "$W" && again python3 tools/fetch_thirdparty.py && again bash "$PORT/tools/fetch_block_codecs.sh" && again bash "$PORT/tools/fetch_dxc.sh"
  cp -r "$PORT/thirdparty/." "$W/sdk/thirdparty/"  # the port's changes to files the fetch brings
}
# libjpeg-turbo with NEON (VitaSDK's has no SIMD): the game's pictures are mostly JPEG
get_jpeg() {
  local d="$W.deps"; rm -rf "$d/src" "$d/build_ljt"; mkdir -p "$d/src"
  again curl -sSfL -o "$d/ljt.tar.gz" "https://github.com/libjpeg-turbo/libjpeg-turbo/releases/download/$LJT/libjpeg-turbo-$LJT.tar.gz"
  tar -xzf "$d/ljt.tar.gz" -C "$d/src"
  cmake -S "$d/src/libjpeg-turbo-$LJT" -B "$d/build_ljt" -G Ninja -DCMAKE_TOOLCHAIN_FILE="$VITASDK/share/vita.toolchain.cmake" \
    -DCMAKE_BUILD_TYPE=Release -DENABLE_SHARED=OFF -DENABLE_STATIC=ON -DWITH_SIMD=ON -DWITH_TURBOJPEG=OFF \
    -DCMAKE_C_FLAGS="-mcpu=cortex-a9 -mfpu=neon -mfloat-abi=hard" -DCMAKE_INSTALL_PREFIX="$d/ljt_neon"
  ninja -C "$d/build_ljt" install
}
get_dxtenc() {  # the texture compressor of the data folder
  mkdir -p "$W.dxt" && again curl -sSfL -o "$W.dxt/stb_dxt.h" "https://raw.githubusercontent.com/nothings/stb/$STB/stb_dxt.h"
  "$CC_HOST" -O2 -I"$W.dxt" -o "$W.dxt/dxtenc" "$PORT/tools/dxtenc/dxtenc.c"
}
get_game() {
  rm -rf "$W/assets/game_root"; mkdir -p "$W/assets" && python3 "$PORT/tools/stfs_extract.py" "$PKG" "$W/assets/game_root"
  [ -f "$W/assets/game_root/default.xex" ] && [ -f "$W/assets/game_root/resources/resources.xpr" ] ||
    die "this is not the Feeding Frenzy package: no default.xex and resources/resources.xpr in it"
}
# (from nothing each time: its last passes must not see their own output)
translate() {
  cd "$W" && bash "$PORT/tools/build_codegen.sh"
  local rex="$W/sdk/out/linux-amd64/rexglue"; [ -x "$rex" ] || rex="$(find "$W/sdk/out" "$W/out/host" -type f -name rexglue -perm -u+x | head -1)"
  mkdir -p "$GEN/assets/game_root" "$GEN/out" && cp "$W/assets/game_root/default.xex" "$GEN/assets/game_root/"
  rm -rf "$GEN/app/generated"; mkdir -p "$GEN/app/generated/default"
  # which function goes into which file: the port's changes go by these files
  zstd -dqc "$PORT/codegen.partition.json.zst" > "$GEN/app/generated/default/codegen.partition.json"
  FF_WORK="$GEN" REX="$rex" bash "$PORT/tools/codegen.sh"
  rm -rf "$W/app/generated" && cp -r "$GEN/app/generated" "$W/app/generated" && mkdir -p "$W/out" && cp "$GEN/out/default_image.bin" "$W/out/"
  sed -i "s|$GEN/|$W/|g" "$W/app/generated/default/codegen.d"
  python3 "$PORT/tools/ff1_direct_to_hook.py" "$W" $REDIRECTS
  cp "$PORT/generated/hot/"*.inc "$W/app/generated/hot/"  # the port's list of hand-written functions in the translated code
  touch "$W/app/generated/default/codegen.build.stamp"
}
# Renut's renderer wants the shader containers of the game's program; on the Vita its cache stays empty (the game makes its
# shaders while it runs: vita_shaders.pack), so this only has to exist
shader_dump() { cd "$W" && python3 tools/renut_shader_dump.py --image out/default_image.bin --out out/renut_shader_dump; }
release_switches() {  # the program no longer looks for the test switches used while the port was made
  cd "$W" && git checkout -- app/src sdk/src app/thirdparty/plume && python3 "$PORT/patches/apply_vita_release.py" "$W"
}
if [ $DATA_ONLY = 1 ]; then
step dxtenc "the texture compressor" get_dxtenc
step game "your copy of the game" get_game
else
step sources "the sources" get_sources
step thirdparty "third-party sources" get_thirdparty
step jpeg "libjpeg-turbo for the Vita" get_jpeg
step dxtenc "the texture compressor" get_dxtenc
step game "your copy of the game" get_game
step translate "translating the game's program to C++" translate
step shaders "the game's shaders" shader_dump
step release "the release switches" release_switches
fi

# --- the game's data for the Vita ----------------------------------------------------------------------------------------
G="$W/assets/game_root"; D="$OUT/feedingfrenzy"
# Vita buttons in the prompts and the help screen, the Exit button, the Options screen's 60 FPS row, the Achievements pages
prompts() { rm -rf "$W/out/res_vita"; mkdir -p "$W/out/res_vita" && python3 "$PORT/tools/ff1_vita_ui.py" "$G/resources" "$W/out/res_vita"; }
rest() {
  rm -rf "$D" && mkdir -p "$D/game_root" "$D/cache"
  (cd "$G" && find . -type f ! -path ./resources/resources.xpr ! -path ./resources/resources2.xpr -exec cp --parents {} "$D/game_root/" \;)
  cp "$W/out/res_vita/resources.xpr" "$W/out/res_vita/resources2.xpr" "$D/game_root/resources/"
}
textures() { FF1_DXTENC="$W.dxt/dxtenc" python3 "$PORT/tools/ff1_small_files.py" "$G" "$D/cache/ff1_small.pack"; }
# the picture of the first start, while the Vita compiles the shaders
shader_screen() { python3 "$PORT/tools/ff1_shader_screen_art.py" "$G" "$G/resources" "$D/cache/shader_screen.bin"; }
# (the game makes its shaders itself while it runs: they can't be taken from its program file)
shader_pack() { cp "$PORT/vita/vita_shaders.pack" "$D/"; }
step prompts "Vita buttons and menus" prompts
step rest "the game's files" rest
step textures "textures for the Vita" textures
step screen "the shader screen" shader_screen
step pack "the shader pack" shader_pack

# --- the program ---------------------------------------------------------------------------------------------------------
# The LiveArea pictures and the trophies come from the game's own art: made here from your copy, never shared.
livearea() {
  rm -rf "$W/vita_la" && mkdir -p "$W/vita_la/sce_sys" "$W/vita_la/licenses" && cp "$PORT/vita/licenses/LICENSES.txt" "$W/vita_la/licenses/"
  python3 "$PORT/tools/ff1_livearea_art.py" "$G" "$G/resources" "$W/vita_la/sce_sys" --credit "Ported by creeperhat4-del"
}
trophies() { rm -rf "$W/trophy_pack" && python3 "$PORT/tools/ff1_trophy_pack.py" "$W/out/default_image.bin" "$G" "$W/trophy_pack/NPWR93331_00"; }
configure() {
  mkdir -p "$W/out/vita"; cp "$PORT/hot_order.ld" "$W/out/vita/"
  local tc="$W/tools/vita/cmake/vita-arm.cmake"  # no path of this PC in the program:
  grep -q file-prefix-map "$tc" || sed -i "s|set(_VITA_ARCH_FLAGS \"|&-ffile-prefix-map=$W=. -ffile-prefix-map=$W.deps=deps |" "$tc"
  REXGLUE_VITA_TROPHY_PACK="$W/trophy_pack/NPWR93331_00" cmake -G Ninja -S "$W/app" -B "$W/out/vita" \
    -DCMAKE_TOOLCHAIN_FILE="$tc" -DCMAKE_BUILD_TYPE=Release \
    -DFEEDINGFRENZY_GUEST_WINDOW=ON -DFEEDINGFRENZY_RENUT_RENDERER=ON -DFEEDINGFRENZY_NATIVE_RENDERER=OFF -DREXGLUE_BUILD_TESTS=OFF \
    -DFEEDINGFRENZY_VITA_SCE_SYS="$W/vita_la/sce_sys" -DFF1_JPEG_NEON_PREFIX="$W.deps/ljt_neon"
}
if [ $DATA_ONLY = 0 ]; then
step livearea "the LiveArea pictures" livearea
step trophies "the trophies" trophies
step configure "configuring" configure
say "compiling with $JOBS jobs (the first time: an hour or more)"
nice -n 10 ninja -C "$W/out/vita" -j "$JOBS" > "$LOG/compile.log" 2>&1 || { grep -m5 -A6 "error" "$LOG/compile.log" >&2; die "compiling failed: $LOG/compile.log"; }
cp "$W/out/vita/feedingfrenzy.vpk" "$OUT/feedingfrenzy.vpk"
fi
rm -rf "$W/out/res_vita"
say "finished"
[ $DATA_ONLY = 1 ] || echo "   $OUT/feedingfrenzy.vpk: install it with VitaShell"
echo "   $OUT/feedingfrenzy/: copy this folder to ux0:data/ ($(du -sh "$D" | cut -f1)). It is made from your game: do not share it."
