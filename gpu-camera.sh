#!/usr/bin/env bash
# Run as the regular desktop user. Only APT installation needs sudo.
set -euo pipefail
export LC_ALL=C
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
script_path=$(realpath -- "${BASH_SOURCE[0]}")
cd /
[[ $EUID != 0 ]] || { echo 'Run without sudo. APT will ask for the password.'; exit 1; }
source /etc/os-release
[[ "$VERSION_CODENAME" == resolute && $(cat /sys/class/dmi/id/product_name) == 21V8* &&
   $(cat /sys/bus/pci/devices/0000:00:05.0/device) == 0xb05d &&
   $(cat /sys/bus/pci/devices/0000:00:02.0/device) == 0xb090 &&
   $(uname -r) == *-generic ]] || { echo 'Hardware or OS mismatch. No changes made.'; exit 1; }

sensor=/sys/bus/i2c/devices/i2c-TBE20A0:00
verify() {
    local rc=0
    if command -v vainfo >/dev/null && vainfo --display drm --device /dev/dri/renderD128; then
        echo 'VA-API initialized on the Intel render device.'
    else
        echo 'VA-API could not be verified.'
        rc=1
    fi
    if [[ -L "$sensor/driver" ]]; then
        echo "Sensor driver bound to $(basename "$(readlink -f "$sensor/driver")")."
    else
        echo 'No driver bound to TBE20A0.'
        rc=1
    fi
    for component in libcamerasrc pipewiresrc; do
        gst-inspect-1.0 "$component" >/dev/null 2>&1 || { echo "Missing GStreamer component $component"; rc=1; }
    done
    if journalctl -b -k --no-pager -o cat 2>/dev/null | grep -F 'PXP requires PTL GSC'; then
        echo 'Protected-content firmware still needs a newer Ubuntu graphics firmware release.'
    fi
    echo 'For the live test, open the lid and privacy shutter and launch GNOME Camera (Snapshot).'
    return "$rc"
}
case ${1:-install} in
    --check) verify; exit ;;
    --simulate|install) ;;
    *) echo 'Options are --simulate or --check'; exit 2 ;;
esac
# Ubuntu distributes IMX471 in the IPU6 package, including for IPU7 cameras.
packages=(intel-media-va-driver-non-free vainfo gnome-snapshot libspa-0.2-libcamera libcamera-ipa
          linux-modules-ipu6-generic linux-modules-ipu7-generic)
fw=linux-firmware-intel-graphics
installed=$(dpkg-query -W -f='${Version}' "$fw" 2>/dev/null || :)
candidate=$(apt-cache policy "$fw" | awk '/Candidate:/ {print $2}')
if [[ -n "$installed" && "$candidate" != '(none)' && -n "$candidate" ]] && dpkg --compare-versions "$candidate" gt "$installed"; then
    packages+=("$fw")
fi
args=(--no-install-recommends --no-remove install "${packages[@]}")
plan=$(apt-get -s "${args[@]}") || { echo "$plan"; exit 1; }
printf '%s\n' "$plan"
# Decline kernel changes, package removals and unrelated installations or upgrades.
while read -r action pkg rest; do
    case "$action" in
        Remv|Purg) echo "Removal refused for $pkg"; exit 1 ;;
        Inst)
            case "$pkg" in
                intel-media-va-driver-non-free|vainfo|libva-wayland2|libigdgmm12|linux-firmware-intel-graphics|gnome-snapshot|gstreamer1.0-gtk4|gstreamer1.0-libcamera|gstreamer1.0-plugins-extra|libcamera-ipa|libcamera0.7|libspa-0.2-libcamera|libyuv0|liblttng-ust-common1t64|liblttng-ust-ctl6|liblttng-ust1t64|linux-modules-ipu[67]-generic|linux-main-modules-ipu[67]-"$(uname -r)") ;;
                *) echo "Unexpected dependency $pkg. No changes made."; exit 1 ;;
            esac
            if [[ "$rest" == '['* && "$pkg" != linux-firmware-intel-graphics ]]; then
                echo "Unexpected upgrade of $pkg. No changes made."; exit 1
            fi ;;
    esac
done <<< "$plan"
echo 'Package scope check passed.'
[[ ${1:-install} != --simulate ]] || exit 0
sudo /usr/bin/apt-get "${args[@]}"
if modinfo -F alias imx471 2>/dev/null | grep -i TBE20A0; then
    echo 'Installed IMX471 module advertises the TBE20A0 sensor.'
else
    echo 'Warning — no matching sensor alias found. Camera support remains unconfirmed.'
fi
if ! vainfo --display drm --device /dev/dri/renderD128; then
    echo 'VA-API test failed. Check again after restarting.'
fi
echo 'Restart when ready to load the new drivers. No automatic restart.'
printf 'After restarting, run bash %q --check\n' "$script_path"
