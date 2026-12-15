#!/usr/bin/env bash
set -euo pipefail
launcher=$(realpath -- "${BASH_SOURCE[0]}")
project_dir=$(dirname -- "$launcher")
build="$project_dir/current"
export GHOSTTY_RESOURCES_DIR="$build/share/ghostty"

if [[ ${1:-} == +* ]]; then
    exec "$build/bin/ghostty" "$@"
fi

# Start the patched binary even if an Ubuntu Ghostty process is already running.
exec "$build/bin/ghostty" --gtk-single-instance=false "$@"
