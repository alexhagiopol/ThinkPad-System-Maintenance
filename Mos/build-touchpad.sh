#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
state="${XDG_DATA_HOME:-$HOME/.local/share}/mos-for-ubuntu"
mkdir -p -- "$state"
stage=$(mktemp "$state/libmos-touchpad.XXXXXX")
trap 'rm -f -- "$stage"' EXIT
cc -std=c11 -shared -fPIC -fvisibility=hidden -O2 -Wall -Wextra -Werror \
    -Wl,-z,defs touchpad.c -ldl -lpthread -lm -o "$stage"
chmod 0644 -- "$stage"
mv -fT -- "$stage" "$state/libmos-touchpad.so"
