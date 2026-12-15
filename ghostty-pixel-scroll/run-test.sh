#!/usr/bin/env bash
set -euo pipefail
project_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
binary="$project_dir/current/bin/ghostty"
if [[ ! -x "$binary" ]]; then
    printf '%s\n' 'The test build is not present.' >&2
    exit 1
fi
export GHOSTTY_RESOURCES_DIR="$project_dir/current/share/ghostty"
if [[ ${1:-} == +* ]]; then
    exec "$binary" "$@"
fi
exec "$binary" --gtk-single-instance=false \
    --class=com.mitchellh.ghostty.PixelScrollTest \
    --title="Ghostty Pixel Scroll Test" "$@" 2> >(tee "$project_dir/test-window.log" >&2)
