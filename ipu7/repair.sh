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
    if [[ -e $dest ]]; then
        [[ -f $ko ]] && cmp -s "$ko" "$dest" || fail "Override differs from the local build. No changes made."
        sudo rm -- "$dest"
        sudo depmod -a "$k"
        if sudo lsinitramfs "/boot/initrd.img-$k" | grep -F "updates/thinkpad-ipu7/$name.ko" >/dev/null; then
            sudo update-initramfs -u -k "$k"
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
    if path=$(modinfo -n "$name" 2>/dev/null); then
        echo "Selected driver: $path"
    else
        echo 'Module lookup unavailable. Run repair.sh to repair the indexes.'
    fi
    echo "Running source ID: $(cat /sys/module/intel_ipu7_isys/srcversion)"
    if [[ -f "$ko" && $(cat /sys/module/intel_ipu7_isys/srcversion) == "$(modinfo -F srcversion "$ko")" ]]; then
        echo 'Patched module is running. Check motion with GNOME Camera.'
    else
        echo 'Patched module is not running.'
    fi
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
if [[ -e "$dest" ]]; then
    cmp -s "$ko" "$dest" || fail 'Another override exists'
    echo 'Module already installed. Use --check after a restart.'
    exit
fi
selected "$base" || fail 'Unexpected driver override'
# Detect an early-boot copy before changing module selection.
initrd=/boot/initrd.img-$k
(umask 077; sudo lsinitramfs "$initrd" > initrd-list.txt)
refresh=no
if grep -F "/$name.ko" initrd-list.txt >/dev/null; then refresh=yes; fi
rm -f initrd-list.txt
sudo install -d -m 0755 -o root -g root "$updates" "$override"
sudo install -m 0644 -o root -g root "$ko" "$dest"
if ! sudo depmod -a "$k" || ! selected "$dest" || ! cmp -s "$ko" "$dest"; then
    sudo rm -- "$dest"
    sudo depmod -a "$k"
    fail 'Selection check failed. Removed override.'
fi
if [[ $refresh == yes ]]; then
    if ! sudo update-initramfs -u -k "$k"; then
        sudo rm -- "$dest"
        sudo depmod -a "$k"
        fail 'Initramfs update failed. Override removed.'
    fi
fi
echo 'Installed for 7.0.0-48-generic only. Restart and run this script with --check.'
echo 'Open GNOME Camera and compare moving edges under the same lighting. To restore the original module use --undo and reboot.'
