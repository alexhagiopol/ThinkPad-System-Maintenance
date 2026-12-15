#!/usr/bin/env bash
set -euo pipefail
mode=${1:---check}
case "$mode" in
    --check|--apply) ;;
    *) printf '%s\n' 'Use --check or --apply.' >&2; exit 2 ;;
esac

result=0
while IFS='|' read -r schema key expected; do
    if [[ "$mode" == --apply ]]; then
        gsettings set "$schema" "$key" "$expected"
    fi
    actual=$(gsettings get "$schema" "$key")
    if [[ "$actual" != "$expected" ]]; then
        printf '%s %s has %s, expected %s\n' "$schema" "$key" "$actual" "$expected" >&2
        result=1
    fi
done <<'SETTINGS'
org.gnome.shell.keybindings|toggle-overview|['<Super><Shift>0xc9']
org.gnome.desktop.wm.keybindings|switch-to-workspace-left|['<Control>Left']
org.gnome.desktop.wm.keybindings|switch-to-workspace-right|['<Control>Right']
SETTINGS
exit "$result"
