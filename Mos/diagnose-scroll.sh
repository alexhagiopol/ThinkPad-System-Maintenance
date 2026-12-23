#!/usr/bin/env bash
# Run in the affected GNOME session. Print input settings and backend status.
set -u
if (( $# > 1 )) || [[ -n ${1:-} && $1 != --sample ]]; then
    echo 'Usage: bash diagnose-scroll.sh [--sample]' >&2
    exit 2
fi
config="${XDG_CONFIG_HOME:-$HOME/.config}/mos-for-ubuntu/touchpad.conf"
if [[ -r $config ]] && read -r enabled compatible_vertical horizontal smoothing requested < "$config"; then
    printf 'Touchpad settings. Enabled %s, vertical %s%%, horizontal %s%%, smoothing %s%%.\n' \
        "$enabled" "${requested:-$compatible_vertical}" "$horizontal" "$smoothing"
else
    printf 'No saved touchpad settings.\n'
fi

printf 'Session type %s\n' "${XDG_SESSION_TYPE:-unknown}"
filter_loaded=false
shell_pid=$(pgrep -n -u "$(id -u)" -x gnome-shell || true)
if [[ -n $shell_pid && -r /proc/$shell_pid/maps ]]; then
    if matches=$(grep -F '/libmos-touchpad.so' "/proc/$shell_pid/maps" 2>&1); then
        if [[ $matches == *'(deleted)'* ]]; then
            printf 'GNOME has an older copy of the filter loaded. Log out and back in to reload it.\n'
            if [[ -n ${requested:-} ]]; then
                printf 'The saved distance is %s%%. The fallback for older filters is %s%%.\n' \
                    "$requested" "$compatible_vertical"
            fi
            filter_loaded=true
        else
            printf 'GNOME has loaded the touchpad filter.\n'
            filter_loaded=true
        fi
    elif [[ -n $matches ]]; then
        printf 'Unable to inspect the running GNOME process.\n'
    else
        printf 'The touchpad filter is absent from the running GNOME process.\n'
    fi
else
    printf 'Unable to inspect the running GNOME process.\n'
fi

wheel_status=$(systemctl is-active smooth-scroll.service 2>/dev/null) || :
printf 'Mouse wheel service %s\n' "${wheel_status:-unknown}"
if command -v xlsclients >/dev/null && clients=$(xlsclients 2>/dev/null); then
    # The last field is the program name. Print only relevant names.
    x11_apps=$(awk '
        tolower($NF) ~ /(^|\/)(brave(-browser(-stable)?)?|code|vscode)$/ { print $NF }
    ' <<< "$clients" | sort -u)
    if [[ -n $x11_apps ]]; then
        printf 'XWayland clients found among Brave and VS Code\n%s\n' "$x11_apps"
    else
        printf 'No Brave or VS Code XWayland client found. Keep both apps open when checking.\n'
    fi
fi

if [[ ${1:-} == --sample ]]; then
    if [[ $filter_loaded != true || -z ${XDG_RUNTIME_DIR:-} ]]; then
        printf 'The current filter must be loaded in GNOME to take a sample.\n' >&2
        exit 1
    fi
    umask 077
    exec 9>"$XDG_RUNTIME_DIR/mos-scroll-probe.lock"
    if ! flock -n 9; then
        printf 'A scroll sample is already in progress.\n' >&2
        exit 1
    fi
    probe="$XDG_RUNTIME_DIR/mos-scroll-request"
    sample="$XDG_RUNTIME_DIR/mos-scroll-sample"
    if ! temporary=$(mktemp "$XDG_RUNTIME_DIR/mos-scroll-request.XXXXXX"); then exit 1; fi
    cleanup() { rm -f -- "$temporary" "$probe" "$sample"; }
    trap cleanup EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    token=$(date +%s%N)
    printf '%s\n' "$token" > "$temporary" || exit
    mv -fT -- "$temporary" "$probe" || exit
    printf 'Switch to any app and make a vertical two-finger swipe within 20 seconds.\n'
    for ((attempt = 0; attempt < 100; attempt++)); do
        if [[ -f $sample ]] &&
            read -r actual pid active factor blend input output < "$sample" &&
            [[ $actual == "$token" && $pid == "$shell_pid" ]]; then
            printf 'GNOME processed a vertical finger-scroll event.\n'
            printf 'Active %s, distance %s%%, smoothing %s%%. Input %s, output %s.\n' \
                "$active" "$factor" "$blend" "$input" "$output"
            exit
        fi
        sleep 0.2
    done
    printf 'No vertical two-finger event was recorded by this GNOME filter.\n' >&2
    exit 1
fi
