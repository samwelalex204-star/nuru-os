#!/bin/bash
# Make the online-update package for this build: Nuru files, kernel and package list.
# Output: out/nuru-update.tar.gz (+ .sha256). Run after build/image.sh.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$HERE")"
OUT="$ROOT/out"
U="$OUT/update"
rm -rf "$U"
mkdir -p "$U/kernel"
rsync -a "$ROOT/overlay/" "$U/overlay/"
cp "$OUT/kernel/zImage" "$OUT/kernel/"*.dtb "$OUT/kernel/release" "$U/kernel/"
cp -a "$OUT/kernel/modules" "$U/kernel/modules"
cp "$OUT/packages.txt" "$OUT/nuru-release" "$U/"
tar -czf "$OUT/nuru-update.tar.gz" -C "$OUT" update
( cd "$OUT" && sha256sum nuru-update.tar.gz > nuru-update.tar.gz.sha256 )
rm -rf "$U"
ls -la "$OUT"/nuru-update.tar.gz*
