#!/bin/bash
set -euo pipefail
if [[ $# -lt 1 || $# -gt 2 || ( $# == 2 && $2 != --stage ) ]]; then
    printf 'Usage: bash select.sh PROFILE [--stage]\n' >&2
    exit 2
fi
cd -- "$(dirname -- "$0")"
shopt -s nullglob
profiles=()
for file in *.yaml; do
    profiles+=("${file%.yaml}")
done
shopt -u nullglob
dest="$HOME/.config/libcamera/ipa/softisp/imx471.yaml"
valid=false
known=false
if [[ ! -e $dest && ! -L $dest ]]; then
    known=true
fi
for profile in "${profiles[@]}"; do
  if [[ ${1:-} == "$profile" ]]; then valid=true; fi
  if [[ -e $dest ]] && cmp -s "$dest" "$profile.yaml"; then known=true; fi
done
if [[ $valid != true ]]; then
  echo "Choose one of ${profiles[*]}"
  exit 1
fi
if [[ $known != true ]]; then
  echo 'Profile has other edits. Stopping to preserve them.'
  exit 1
fi
mkdir -p -- "$(dirname -- "$dest")"
tmp=$(mktemp "$(dirname -- "$dest")/.profile.XXXXXX")
trap 'rm -f -- "$tmp"' EXIT
cp -- "$1.yaml" "$tmp"
mv -fT -- "$tmp" "$dest"
if [[ ${2:-} == --stage ]]; then exit 0; fi
if ! systemctl --user restart pipewire.service wireplumber.service; then
    printf 'Profile saved. It will take effect the next time the media services start.\n' >&2
    exit 1
fi
