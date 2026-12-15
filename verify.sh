#!/usr/bin/env bash
set -euo pipefail
project=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)

check_project_link() {
    local installed="$HOME/$1" source="$project/$2"
    if [[ ! -L "$installed" || ! "$installed" -ef "$source" ]]; then
        printf 'Expected %s to link to %s\n' "$installed" "$source" >&2
        return 1
    fi
}

check_project_link .local/bin/ghostty ghostty-pixel-scroll/launch.sh
check_project_link .local/bin/codex ghostty-pixel-scroll/codex-inline.sh
check_project_link .local/share/applications/com.mitchellh.ghostty.desktop ghostty-pixel-scroll/com.mitchellh.ghostty.desktop
check_project_link .config/ghostty/config.ghostty ghostty-pixel-scroll/config.ghostty
check_project_link .config/ubuntu-xdg-terminals.list desktop/ubuntu-xdg-terminals.list
check_project_link .config/Code/User/settings.json desktop/vscode/settings.json
check_project_link .config/Code/User/keybindings.json desktop/vscode/keybindings.json
check_project_link .config/brave-local-policy/private-windows-and-leechblock.json desktop/brave/private-windows-and-leechblock.json
check_project_link .config/libcamera/configuration.yaml libcamera/config/configuration.yaml
check_project_link .config/systemd/user/wireplumber.service.d/30-ipu7-camera-access.conf libcamera/config/30-ipu7-camera-access.conf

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
sha256sum --quiet -c "$project/libcamera/installed.sha256"
(cd "$project/ipu7" && sha256sum --quiet -c build.sha256 signed.sha256)
bash "$project/desktop/gnome-settings.sh" --check
printf '%s\n' 'Maintenance configuration verified.'
