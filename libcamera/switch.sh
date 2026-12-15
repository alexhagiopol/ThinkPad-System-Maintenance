#!/bin/bash
set -eu
base="$HOME/.config/systemd/user"
conf="$(dirname -- "$(realpath -- "${BASH_SOURCE[0]}")")/config/60-camera-08.conf"
test -r "$conf"
case ${1:-} in
enable) test -r "$HOME/.local/opt/thinkpad-libcamera-0.8.0/spa-0.2/libcamera/libspa-libcamera.so" ;;
rollback) ;;
*) echo 'Choose enable or rollback'; exit 1 ;;
esac
for service in pipewire wireplumber; do
 file="$base/$service.service.d/60-camera-08.conf"
 if [[ -e "$file" ]] && ! cmp -s "$file" "$conf"; then echo "Unexpected contents in $file"; exit 1; fi
 if [[ $1 = enable ]]; then
   mkdir -p "$(dirname "$file")"
   install -m 0644 -- "$conf" "$file"
 else
   rm -f "$file"
 fi
done
if [[ ${2:-} != --stage ]]; then
 systemctl --user daemon-reload
 systemctl --user restart pipewire.service wireplumber.service
fi
