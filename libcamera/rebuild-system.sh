#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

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
meson install -C build --no-rebuild
bash plugin.sh
build/src/apps/ipa-verify/ipa_verify "$prefix/lib/libcamera/ipa/ipa_softisp.so"
(
    cd "$prefix"
    manifest=$(mktemp)
    trap 'rm -f -- "$manifest"' EXIT
    find . -type f ! -name installed.local.sha256 -print0 | sort -z |
        xargs -0 sha256sum > "$manifest"
    install -m 0600 -- "$manifest" installed.local.sha256
    sha256sum --quiet -c installed.local.sha256
)
