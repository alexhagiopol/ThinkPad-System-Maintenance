#!/bin/bash
set -eu
cd "$(dirname "$0")"
case ${1:-} in
original|highlights|balanced|brighter) ;;
*) echo 'Choose original, highlights, balanced or brighter'; exit 1 ;;
esac
dest="$HOME/.config/libcamera/ipa/softisp/imx471.yaml"
if ! cmp -s "$dest" original.yaml && ! cmp -s "$dest" highlights.yaml && ! cmp -s "$dest" balanced.yaml && ! cmp -s "$dest" brighter.yaml; then
  echo 'Profile has other edits. Stopping to preserve them.'
  exit 1
fi
tmp=$(mktemp "$(dirname "$dest")/.profile.XXXXXX")
trap 'rm -f "$tmp"' EXIT
cp "$1.yaml" "$tmp"
mv "$tmp" "$dest"
if [[ ${2:-} == --stage ]]; then exit 0; fi
systemctl --user restart pipewire.service wireplumber.service
