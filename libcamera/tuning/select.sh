#!/bin/bash
set -eu
cd "$(dirname "$0")"
profiles=(original highlights balanced brighter vivid indoor lift warm)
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
systemctl --user restart pipewire.service wireplumber.service
