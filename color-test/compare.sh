#!/bin/bash
set -eu
cd -- "$(dirname -- "$0")"
dst="$HOME/.config/libcamera/ipa/simple/imx471.yaml"
case "${1:-}" in
  highlights|baseline) ;;
  *) echo "Choose highlights or baseline"; exit 2;;
esac
sha256sum --check profiles.sha256
if ! cmp -s "$dst" baseline.yaml && ! cmp -s "$dst" highlights.yaml; then
    echo 'Active profile changed since the test was prepared. Leaving it alone.' >&2
    exit 1
fi
install -m 600 "$1.yaml" "$dst"
echo "Selected $1. Restarting PipeWire and WirePlumber."
systemctl --user restart pipewire.service wireplumber.service
