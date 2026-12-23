#!/bin/bash
# Manage the Panther Lake IPU7 firmware drop-in and the running kernel's boot image.
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
export LC_ALL=C
umask 077
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

kernel=$(uname -r)
initrd="/boot/initrd.img-$kernel"
dropin=60-thinkpad-ipu7-firmware.conf
installed="/etc/dracut.conf.d/$dropin"
legacy=/etc/initramfs-tools/hooks/initramfs-intel-ipu7-firmware
legacy_sha=a318cdc045b9d064bf6729087c1faf837b604192be005b4d5708378ac44bc056
pci=/sys/bus/pci/devices/0000:00:05.0
firmware=usr/lib/firmware/intel/ipu/ipu7ptl_fw.bin

fail() { printf '%s\n' "$*" >&2; exit 1; }

managed_config() {
    [[ -f $installed && ! -L $installed ]] && cmp -s -- "$dropin" "$installed"
}

archive_has_firmware() {
    local listing paths path installed_firmware
    listing=$(lsinitrd "$initrd") || return 1
    paths=$(awk '
        $1 ~ /^-/ && $5 > 0 && $NF ~ /^(usr\/)?lib\/firmware\/intel\/ipu\/ipu7ptl_fw\.bin(\.(zst|xz))?$/ { print $NF }
    ' <<< "$listing")
    while IFS= read -r path; do
        [[ -n $path ]] || continue
        installed_firmware="/$firmware${path##*ipu7ptl_fw.bin}"
        if [[ -s $installed_firmware ]] && lsinitrd -f "$path" "$initrd" | cmp -s -- "$installed_firmware" -; then
            printf 'Verified firmware in %s\n%s\n' "$initrd" "$path"
            return 0
        fi
    done <<< "$paths"
    return 1
}

remove_legacy_hook() {
    local checksum
    if [[ -f $legacy && ! -L $legacy ]]; then
        checksum=$(sha256sum -- "$legacy")
        if [[ ${checksum%% *} == "$legacy_sha" ]]; then
            rm -- "$legacy"
            printf 'Removed obsolete hook %s\n' "$legacy"
        else
            printf 'Preserved modified hook %s\n' "$legacy" >&2
        fi
    fi
}

action=${1:---install}
case $action in
    --install|--check|--rebuild|--undo) ;;
    *) fail 'Usage: sudo bash ipu7/boot-firmware.sh [--install|--check|--rebuild|--undo]' ;;
esac
[[ $# -le 1 ]] || fail 'Supply at most one option.'
[[ $EUID == 0 ]] || fail 'Run with sudo so the script can inspect the protected boot image.'
[[ $(< /sys/class/dmi/id/product_name) == 21V8* ]] || fail 'Expected a 21V8 ThinkPad.'
[[ $(< "$pci/vendor") == 0x8086 && $(< "$pci/device") == 0xb05d ]] ||
    fail 'Expected the Intel Panther Lake IPU at 0000:00:05.0.'
dpkg-query -S /usr/sbin/update-initramfs | grep -Fxq 'dracut: /usr/sbin/update-initramfs' ||
    fail 'Expected Ubuntu’s Dracut implementation of update-initramfs.'
[[ -s $initrd && ! -L $initrd ]] || fail "Expected a regular boot image at $initrd."

exec 9>/run/lock/thinkpad-ipu7-boot-firmware.lock
flock -x 9

if [[ -e $installed || -L $installed ]]; then
    managed_config || fail "Existing drop-in differs. Preserved $installed."
fi

if [[ $action == --check ]]; then
    managed_config || fail "Dracut drop-in is missing: $installed"
    archive_has_firmware || fail 'The current boot image lacks a matching copy of the installed IPU7 firmware.'
    exit
fi
if [[ $action == --undo && ! -e $installed ]]; then
    printf 'Dracut drop-in is already absent.\n'
    exit
fi
if [[ $action == --rebuild ]]; then
    managed_config || fail 'Install the Dracut drop-in before rebuilding.'
fi
if [[ $action != --undo ]]; then
    [[ -s /$firmware || -s /$firmware.zst || -s /$firmware.xz ]] ||
        fail 'Firmware missing on disk. Check the linux-firmware-intel-graphics package.'
fi
if [[ $action == --install ]] && managed_config && archive_has_firmware; then
    remove_legacy_hook
    exit
fi

# Keep the original image on the same filesystem for atomic recovery on failure.
backup=$(mktemp -d /boot/.thinkpad-ipu7.XXXXXX)
restore=no
cleanup() {
    local status=$?
    trap - EXIT
    if [[ $restore == yes ]]; then
        if ! mv -fT -- "$backup/initrd" "$initrd"; then
            printf 'Boot image rollback failed. Backup remains at %s\n' "$backup/initrd" >&2
            exit 1
        fi
        if [[ -f $backup/dropin ]]; then
            if ! install -m 0644 -- "$backup/dropin" "$installed"; then
                printf 'Drop-in rollback failed. Backup remains at %s\n' "$backup/dropin" >&2
                exit 1
            fi
        elif ! rm -f -- "$installed"; then
            printf 'Could not remove the new drop-in at %s\n' "$installed" >&2
            exit 1
        fi
        printf 'Restored previous boot image at %s\n' "$initrd" >&2
    fi
    rm -rf -- "$backup"
    exit "$status"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
cp -a --reflink=auto -- "$initrd" "$backup/initrd"
if managed_config; then cp -a -- "$installed" "$backup/dropin"; fi
restore=yes

if [[ $action == --undo ]]; then
    rm -- "$installed"
else
    install -m 0644 -- "$dropin" "$installed"
fi
update-initramfs -u -k "$kernel"
[[ -s $initrd ]] || fail 'The rebuilt boot image is missing or empty.'
if [[ $action == --undo ]]; then
    lsinitrd "$initrd" >/dev/null || fail 'Unable to read the rebuilt boot image.'
else
    archive_has_firmware || fail 'The rebuilt image lacks a matching copy of the installed IPU7 firmware.'
fi
restore=no
remove_legacy_hook
printf 'Boot image updated for %s. The next reboot will use it.\n' "$kernel"
