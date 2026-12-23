#!/usr/bin/env bash
# Translates default.xex to C++ in app/generated, then runs the post-codegen passes (as tools/codegen.ps1 -PostPasses of
# feedingfrenzy-nx). build.sh runs it after tools/build_codegen.sh.
set -euo pipefail
ROOT="${FF_WORK:?set FF_WORK to the work folder}"
REX="${REX:-$(find "$ROOT/sdk/out" "$ROOT/out/host" -type f -name rexglue -perm -u+x 2>/dev/null | head -1 || true)}"
[ -x "$REX" ] || { echo "rexglue not found; run tools/build_codegen.sh"; exit 1; }
[ -f "$ROOT/assets/game_root/default.xex" ] || { echo "default.xex missing"; exit 1; }
mkdir -p "$ROOT/out"
echo "== codegen with $REX"
cd "$ROOT/app"
export REX_MAX_JUMP_TABLE_ENTRIES=4096
export REXGLUE_DUMP_IMAGE="$ROOT/out/default_image.bin"
start=$(date +%s)
"$REX" codegen feedingfrenzy_manifest.toml > "$ROOT/out/codegen.log" 2>&1 || { tail -30 "$ROOT/out/codegen.log"; exit 1; }
echo "codegen: $(( $(date +%s) - start )) s"
tail -5 "$ROOT/out/codegen.log"
if [ "${1:-}" != "--no-post" ]; then
  python3 "$ROOT/tools/post_codegen.py" > "$ROOT/out/post_codegen.log" 2>&1 || { tail -30 "$ROOT/out/post_codegen.log"; exit 1; }
  tail -3 "$ROOT/out/post_codegen.log"
  printf 'optimised+perf' > "$ROOT/app/generated/codegen_profile.txt"
fi
echo "generated: $(find "$ROOT/app/generated" -type f | wc -l) files, $(du -sh "$ROOT/app/generated" | cut -f1)"
# feedingfrenzy-vita: the game-independent changes to the generated code (port/patches, from Bejeweled 3's; idempotent).
# Without them the 32-bit build fails (a 4 GB array type in the pch's loop barrier) and the function table is 8 MB larger.
if [ "${1:-}" != "--no-post" ]; then
  for p in apply_vita_arm32 apply_functable_ptrsize apply_vita_cpu_lean apply_vita_window_fast; do
    python3 "$(dirname "$0")/../patches/$p.py" "$ROOT" | tail -1
  done
fi
