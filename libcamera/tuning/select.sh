#!/bin/bash
set -eu
if [[ $# -lt 1 || $# -gt 2 || ( $# == 2 && $2 != --stage ) ]]; then
    printf 'Usage: bash select.sh PROFILE [--stage]\n' >&2
    exit 2
fi
cd "$(dirname "$0")"
profiles=(original highlights balanced brighter vivid indoor lift warm warm-highlights)
dest="$HOME/.config/libcamera/ipa/softisp/imx471.yaml"
valid=false
known=false
for profile in "${profiles[@]}"; do
  if [[ ${1:-} == "$profile" ]]; then valid=true; fi
  if cmp -s "$dest" "$profile.yaml"; then known=true; fi
done
if [[ $valid != true ]]; then
  echo "Choose one of ${profiles[*]}"
  exit 1
fi
if [[ $known != true ]]; then
  echo 'Profile has other edits. Stopping to preserve them.'
  exit 1
fi
tmp=$(mktemp "$(dirname "$dest")/.profile.XXXXXX")
trap 'rm -f "$tmp"' EXIT
cp "$1.yaml" "$tmp"
mv "$tmp" "$dest"
if [[ ${2:-} == --stage ]]; then exit 0; fi
if ! systemctl --user restart pipewire.service wireplumber.service; then
    printf 'Profile saved. It will take effect the next time the media services start.\n' >&2
    exit 1
fi
