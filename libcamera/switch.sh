#!/bin/bash
set -euo pipefail
base="$HOME/.config/systemd/user"
conf="$(dirname -- "$(realpath -- "${BASH_SOURCE[0]}")")/config/60-camera-08.conf"
plugin="$HOME/.local/opt/thinkpad-libcamera-0.8.0/spa-0.2/libcamera/libspa-libcamera.so"
services=(pipewire.service wireplumber.service)
fail() { printf '%s\n' "$*" >&2; exit 1; }

[[ $# -ge 1 && $# -le 2 && ( $# == 1 || $2 == --stage ) ]] ||
    fail 'Usage: bash switch.sh {enable|rollback} [--stage]'
test -r "$conf"
case $1 in
    enable)
        [[ -r $plugin ]] || fail "Missing camera plugin: $plugin"
        version=$(LC_ALL=C pipewire --version)
        grep -Fxq 'Linked with libpipewire 1.6.2' <<< "$version" ||
            fail 'This camera plugin was built for PipeWire 1.6.2.'
        ;;
    rollback) ;;
    *) fail 'Choose enable or rollback.' ;;
esac

mkdir -p -- "$base"
exec 9>"$base/.thinkpad-camera-switch.lock"
flock -x 9
files=()
for service in "${services[@]}"; do
    file="$base/$service.d/60-camera-08.conf"
    [[ ! -L $file ]] && { [[ ! -e $file ]] || { [[ -f $file ]] && cmp -s -- "$file" "$conf"; }; } ||
        fail "Unexpected contents in $file. Both services were preserved."
    files+=("$file")
done

backup=$(mktemp -d "$base/.camera-switch.XXXXXX")
changed=()
reload_started=false
restore() {
    local status=$? index file failed=false
    trap - EXIT
    if (( status != 0 )); then
        for index in "${changed[@]}"; do
            file=${files[index]}
            if [[ -f $backup/$index ]]; then
                mv -fT -- "$backup/$index" "$file" || failed=true
            else
                rm -f -- "$file" || failed=true
            fi
        done
        if $reload_started; then
            systemctl --user daemon-reload && systemctl --user restart "${services[@]}" || failed=true
        fi
        if $failed; then
            printf 'Camera switch rollback failed. Backup directory: %s\n' "$backup" >&2
            exit 1
        fi
        printf 'Previous camera settings restored.\n' >&2
    fi
    rm -rf -- "$backup"
    exit "$status"
}
trap restore EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

for index in "${!files[@]}"; do
    file=${files[index]}
    if [[ $1 == enable && ! -e $file ]]; then
        mkdir -p -- "$(dirname -- "$file")"
        install -m 0644 -- "$conf" "$backup/new"
        changed+=("$index")
        mv -fT -- "$backup/new" "$file"
    elif [[ $1 == rollback && -e $file ]]; then
        cp -a -- "$file" "$backup/$index"
        changed+=("$index")
        rm -- "$file"
    fi
done

if [[ ${2:-} != --stage ]]; then
    reload_started=true
    systemctl --user daemon-reload
    systemctl --user restart "${services[@]}"
fi
