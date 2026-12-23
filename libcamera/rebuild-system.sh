#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
[[ $EUID != 0 ]] || { echo 'Run the camera build as your desktop user.' >&2; exit 1; }

if [[ -e build || -e plugin ]]; then
    printf 'Move the previous build and plugin directories aside before rebuilding.\n' >&2
    exit 1
fi
test "$(git -C downloads/libcamera rev-parse HEAD)" = df8e348d64b4932a0676256ed24f0da3ee9438bc
test "$(git -C downloads/pipewire rev-parse HEAD)" = 95da54a482b68475958bbc3fa572a9c20df0df74
test "$(pkg-config --modversion libpipewire-0.3)" = 1.6.2

export THINKPAD_USE_SYSTEM_TOOLCHAIN=1
source env.sh
bash setup.sh
ninja -C build
bash install-build.sh
