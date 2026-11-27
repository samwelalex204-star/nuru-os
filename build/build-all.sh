#!/bin/bash
# Build everything on one Ubuntu machine (e.g. WSL2 on Windows): kernel, then the image.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
"$HERE/kernel.sh"
sudo "$HERE/image.sh"
