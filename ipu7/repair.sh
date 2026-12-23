#!/bin/bash
# Run as the regular desktop user. Stock Ubuntu modules are never overwritten.
set -euo pipefail
export LC_ALL=C PATH=/usr/sbin:/usr/bin:/sbin:/bin
# depmod creates public module indexes using the caller's file creation mask.
umask 022
cd -- "$(dirname -- "$0")"
k=7.0.0-48-generic
name=intel-ipu7-isys
base=/lib/modules/$k/kernel/drivers/staging/media/ipu7/$name.ko.zst
dest=/lib/modules/$k/updates/thinkpad-ipu7/$name.ko
cert=$PWD/signed/ipu7.der
ko=$PWD/signed/$name.ko
fail() { echo "$*" >&2; exit 1; }
[[ $# -le 1 ]] || fail 'Expected no arguments, --check, --undo, or --permissions-only'
[[ $EUID != 0 ]] || fail "Run without sudo"
[[ $(cat /sys/class/dmi/id/product_name) == 21V8* ]] || fail "Unexpected machine"
module_tree=/lib/modules/$k
updates=$module_tree/updates
override=$updates/thinkpad-ipu7
enrollment() {
    # mokutil --test-key can exit 0 even when it prints "is not enrolled".
    # Match the full DER certificate in the active shim database instead.
    sudo cat /sys/firmware/efi/mok-variables/MokListRT | python3 -I -c '
import sys
from pathlib import Path
key = Path(sys.argv[1]).read_bytes()
db = sys.stdin.buffer.read()
if not key or not db:
    sys.exit("Missing key or unreadable MOK list")
print("yes" if key in db else "no")
' "$cert"
}
restore_indexes() {
    for path in "$updates" "$override"; do
        [[ ! -L $path ]] || fail "Unexpected symlink at $path"
        if [[ -d $path && ( ! -x $path || ! -r $path ) ]]; then
            sudo chmod 0755 -- "$path"
        fi
    done
    if [[ ! -r $module_tree/modules.dep.bin || ! -r $module_tree/modules.alias.bin ]]; then
        echo "Restoring module index permissions for $k"
        sudo depmod -a "$k"
    fi
    for index in modules.{dep,dep.bin,alias,alias.bin,symbols,symbols.bin,softdep,weakdep,devname,builtin.bin,builtin.alias.bin}; do
        [[ -r $module_tree/$index ]] || fail "Unreadable index $index. Stopping before installation."
    done
    modinfo -k "$k" -n "$name" >/dev/null || fail "Module lookup failed after index repair."
}
selected() {
    local path
    path=$(modinfo -k "$k" -n "$name") || return 1
    [[ -n $path && "$path" -ef "$1" ]]
}
initrd="/boot/initrd.img-$k"
initrd_modules() {
    sudo lsinitramfs "$initrd" || fail "Unable to inspect $initrd. No driver files changed."
}
refresh_boot_image() {
    sudo /bin/bash -s -- "$k" "$initrd" <<'ROOT'
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
umask 077
kernel=$1
image=$2
exec 9>/run/lock/thinkpad-ipu7-boot-firmware.lock
flock -x 9
[[ -s $image && ! -L $image ]]
backup=$(mktemp -d "$(dirname -- "$image")/.thinkpad-ipu7-driver.XXXXXX")
restore=false
cleanup() {
    local result=$?
    trap - EXIT
    if $restore; then
        if ! mv -fT -- "$backup/initrd" "$image"; then
            printf 'Boot image rollback failed. Backup remains at %s\n' "$backup/initrd" >&2
            exit 1
        fi
        printf 'Restored previous boot image at %s\n' "$image" >&2
    fi
    rm -rf -- "$backup"
    exit "$result"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
cp -a --reflink=auto -- "$image" "$backup/initrd"
restore=true
update-initramfs -u -k "$kernel"
[[ -s $image ]]
lsinitramfs "$image" >/dev/null
restore=false
ROOT
}
case ${1:-} in
    --undo|--check|--permissions-only|'') ;;
    *) fail 'Expected no arguments, --check, --undo, or --permissions-only' ;;
esac
if [[ ${1:-} != --check ]]; then
    restore_indexes
    if [[ ${1:-} == --permissions-only ]]; then
        echo 'Module permissions and lookup verified.'
        exit
    fi
fi
if [[ ${1:-} == --undo ]]; then
    if [[ -e $dest || -L $dest ]]; then
        [[ -f $ko && ! -L $dest ]] && cmp -s "$ko" "$dest" || fail "Override differs from the local build. No changes made."
        listing=$(initrd_modules) || exit 1
        sudo rm -- "$dest"
        if ! sudo depmod -a "$k" || ! selected "$base" ||
            { grep -F "updates/thinkpad-ipu7/$name.ko" <<< "$listing" >/dev/null &&
                ! refresh_boot_image; }; then
            sudo install -m 0644 -o root -g root -- "$ko" "$dest" && sudo depmod -a "$k" ||
                fail 'Unable to restore the previous driver after rollback failed.'
            fail 'Unable to switch to the Ubuntu driver. Previous override restored on disk.'
        fi
        echo 'Ubuntu camera driver restored on disk. Restart to use it.'
    fi
    if [[ -f $cert && $(enrollment) == yes ]]; then
        echo "To remove just the enrolled IPU7 certificate, run sudo mokutil --delete '$cert' and confirm Delete MOK on reboot."
    fi
    exit
fi
[[ $(uname -r) == "$k" && $(modinfo -F srcversion "$base") == BBA403B7CAFDF4F80D95AC3 ]] || fail "Different kernel or driver. Re-evaluate the need for this workaround."
[[ $(mokutil --sb-state) == 'SecureBoot enabled'* ]] || fail "Expected Secure Boot enabled"
if [[ ${1:-} == --check ]]; then
    path=$(modinfo -n "$name") || fail 'Module lookup unavailable. Run repair.sh to repair the indexes.'
    echo "Selected driver: $path"
    running=$(cat /sys/module/intel_ipu7_isys/srcversion) || fail 'The capture module is not loaded.'
    echo "Running source ID: $running"
    [[ -f $ko && $path -ef $dest && $running == "$(modinfo -F srcversion "$ko")" ]] ||
        fail 'Patched capture driver verification failed.'
    echo 'Patched module is running. Check motion with GNOME Camera.'
    journalctl -b -o cat _UID="$(id -u)" _COMM=pipewire | grep -E 'Using tuning file|configuring streams:|imx471.yaml' | tail -6 || :
    exit
fi
[[ $# == 0 ]] || fail "Expected no arguments, --check, or --undo"
if [[ ! -e build.sha256 ]]; then bash ./build.sh; fi
if [[ ! -e "$ko" && ! -e "$cert" ]]; then python3 -I sign.py --sign; sha256sum signed/* > signed.sha256; fi
python3 -I sign.py --verify
sha256sum -c signed.sha256
[[ $(modinfo -F vermagic "$ko") == "$(modinfo -F vermagic "$base")" && $(modinfo -F signer "$ko") == 'ThinkPad IPU7 7.0.0-48 capture fix' ]] || fail 'Signature identity or kernel version mismatch.'
trusted=$(enrollment) || fail 'Unable to verify the active MOK database. No module installed.'
if [[ $trusted != yes ]]; then
    pending=$(sudo mokutil --list-new)
    [[ -z "$pending" ]] || fail 'Pending enrollment exists. Resolve it first. No module installed.'
    echo 'Secure Boot requires enrollment of the displayed module-only key.'
    echo 'Use a temporary password for mokutil. The signing private key has already been discarded.'
    sudo mokutil --import "$cert"
    pending=$(sudo mokutil --list-new)
    [[ -n "$pending" ]] || fail 'No enrollment request found after import. Do not restart yet.' 
    echo 'Restart, choose Enroll MOK, check the certificate, then Continue, Yes, enter the temporary password and reboot.'
    echo 'Run this same command again after enrollment. Ubuntu’s original driver is still in use.'
    exit
fi
if [[ -e $dest || -L $dest ]]; then
    [[ ! -L $dest ]] && cmp -s "$ko" "$dest" || fail 'Another override exists'
    if ! selected "$dest"; then
        sudo depmod -a "$k"
        selected "$dest" || fail 'The installed override was not selected after rebuilding the module indexes.'
    fi
    echo 'Module already installed. Use --check after a restart.'
    exit
fi
selected "$base" || fail 'Unexpected driver override'
# Detect an early-boot copy before changing module selection.
listing=$(initrd_modules) || exit 1
refresh=no
if grep -F "/$name.ko" <<< "$listing" >/dev/null; then refresh=yes; fi
sudo install -d -m 0755 -o root -g root "$updates" "$override"
sudo install -m 0644 -o root -g root "$ko" "$dest"
if ! sudo depmod -a "$k" || ! selected "$dest" || ! cmp -s "$ko" "$dest"; then
    sudo rm -- "$dest"
    sudo depmod -a "$k"
    fail 'Selection check failed. Removed override.'
fi
if [[ $refresh == yes ]]; then
    if ! refresh_boot_image; then
        sudo rm -- "$dest"
        sudo depmod -a "$k"
        fail 'Initramfs update failed. Override removed.'
    fi
fi
echo 'Installed for 7.0.0-48-generic only. Restart and run this script with --check.'
echo 'Open GNOME Camera and compare moving edges under the same lighting. To restore the original module use --undo and reboot.'
