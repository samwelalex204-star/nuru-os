#!/bin/bash
# Build the Surface RT kernel (Open Surface RT's grate-linux tree) for Nuru OS.
# Output: out/kernel/{zImage, tegra30-microsoft-surface-rt-efi.dtb, modules/}
# Runs on an x86_64 Ubuntu machine with internet (GitHub Actions or WSL).
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$HERE")"
OUT="$ROOT/out/kernel"
SRC="$ROOT/out/src/grate-linux"
KERNEL_REPO="${KERNEL_REPO:-https://github.com/Open-Surface-RT/grate-linux.git}"
KERNEL_BRANCH="${KERNEL_BRANCH:-master}"
DTB=tegra30-microsoft-surface-rt-efi.dtb
JOBS="$(nproc)"
export ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf-

if ! command -v arm-linux-gnueabihf-gcc >/dev/null; then
  sudo apt-get update
  sudo apt-get install -y gcc-arm-linux-gnueabihf bc bison flex libssl-dev make git cpio kmod
fi

mkdir -p "$(dirname "$SRC")" "$OUT"
if [ ! -d "$SRC/.git" ]; then
  git clone --depth 1 --branch "$KERNEL_BRANCH" "$KERNEL_REPO" "$SRC"
fi
cd "$SRC"

make tegra_defconfig
./scripts/kconfig/merge_config.sh -m .config "$HERE/nuru-kernel.config"
make olddefconfig

# Report any Nuru option that did not stick (unknown in this tree or blocked by a dependency).
echo "== Kernel options that did not apply as requested:"
grep -E '^CONFIG_[A-Z0-9_]+=[ym]' "$HERE/nuru-kernel.config" | while IFS= read -r line; do
  grep -qx "$line" .config || echo "   $line"
done

make -j"$JOBS" zImage modules
make -j"$JOBS" "$DTB"

rm -rf "${OUT:?}"/*
cp arch/arm/boot/zImage "$OUT/zImage"
cp "arch/arm/boot/dts/$DTB" "$OUT/$DTB"
make INSTALL_MOD_PATH="$OUT/modules" INSTALL_MOD_STRIP=1 modules_install
rm -f "$OUT"/modules/lib/modules/*/build "$OUT"/modules/lib/modules/*/source
cp .config "$OUT/config"
make -s kernelrelease > "$OUT/release"
echo "== Kernel $(cat "$OUT/release") built:"
ls -la "$OUT"
