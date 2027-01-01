#!/usr/bin/env bash
set -euo pipefail
project=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)

bash "$project/desktop/restore-links.sh" --check

test "$(xdg-terminal-exec --print-cmd)" = "$project/ghostty-pixel-scroll/launch.sh"
"$project/ghostty-pixel-scroll/launch.sh" +validate-config
cmp "$project/desktop/brave/private-windows-and-leechblock.json" /etc/brave/policies/managed/private-windows-and-leechblock.json
for service in pipewire wireplumber; do
    cmp "$project/libcamera/config/60-camera-08.conf" "$HOME/.config/systemd/user/$service.service.d/60-camera-08.conf"
done
match=0
for profile in "$project"/libcamera/tuning/*.yaml; do
    if cmp -s "$profile" "$HOME/.config/libcamera/ipa/softisp/imx471.yaml"; then
        printf 'Active camera profile %s\n' "${profile##*/}"
        match=1
        break
    fi
done
test "$match" -eq 1
camera_prefix="$HOME/.local/opt/thinkpad-libcamera-0.8.0"
if [[ -r "$camera_prefix/installed.local.sha256" ]]; then
    (cd "$camera_prefix" && sha256sum --quiet -c installed.local.sha256)
else
    sha256sum --quiet -c "$project/libcamera/installed.sha256"
fi
(cd "$project/ipu7" && sha256sum --quiet -c build.sha256 signed.sha256)
printf '%s  %s\n' b098d83226b515597743a10da8a0e62222a16d84484bd55f49329aa823c46a93 \
    "$project/ipu7/dkms/ipu7-7.0.0-56.56.tar.xz" | sha256sum --quiet -c -
bash "$project/desktop/gnome-settings.sh" --check
mos_data=${XDG_DATA_HOME:-$HOME/.local/share}
mos_launcher="$mos_data/applications/io.github.ThinkPadMaintenance.MosForUbuntu.desktop"
if [[ ! -s $mos_data/mos-for-ubuntu/libmos-touchpad.so || ! -r $mos_launcher ]] ||
    ! grep -Fxq -- "Exec=/usr/bin/python3 -I \"$project/Mos/app.py\"" "$mos_launcher"; then
    printf 'Mos touchpad library or launcher needs setup. See Mos/README.md.\n' >&2
    exit 1
fi
if ! cmp -s -- "$project/Mos/wheel-settings.py" /usr/local/libexec/mos-for-ubuntu-wheel; then
    printf 'Mos wheel helper needs an update. See Mos/README.md.\n' >&2
    exit 1
fi
printf '%s\n' 'Maintenance configuration verified.'
