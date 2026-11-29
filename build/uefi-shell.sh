#!/bin/bash
# Build the EDK2 UEFI Shell for 32-bit ARM (Surface RT boots Linux from this shell
# via startup.nsh, the method the Open Surface RT community uses).
# Output: out/uefishell/Shell.efi
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$HERE")"
OUT="$ROOT/out/uefishell"
SRC="$ROOT/out/src/edk2"
TAG="${EDK2_TAG:-edk2-stable202302}"   # last series that still builds 32-bit ARM cleanly

if ! command -v arm-linux-gnueabihf-gcc >/dev/null || ! command -v iasl >/dev/null; then
  sudo apt-get update
  sudo apt-get install -y gcc-arm-linux-gnueabihf build-essential uuid-dev iasl nasm python3 git
fi
mkdir -p "$(dirname "$SRC")" "$OUT"
if [ ! -d "$SRC/.git" ]; then
  git clone --depth 1 --branch "$TAG" --recurse-submodules --shallow-submodules \
    https://github.com/tianocore/edk2.git "$SRC"
fi
cd "$SRC"
make -C BaseTools -j"$(nproc)"
export GCC5_ARM_PREFIX=arm-linux-gnueabihf-
set +u; . ./edksetup.sh; set -u
build -a ARM -t GCC5 -b RELEASE -p ShellPkg/ShellPkg.dsc -m ShellPkg/Application/Shell/Shell.inf
SHELL_EFI="$(find Build -path '*RELEASE_GCC5/ARM*' -name Shell.efi | head -n1)"
cp "$SHELL_EFI" "$OUT/Shell.efi"
ls -la "$OUT"
