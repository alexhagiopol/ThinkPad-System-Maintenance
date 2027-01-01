#!/bin/bash
# Install the IPU7 override for this boot's kernel. Never unload a live driver.
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C
umask 022
cd "$(dirname "$(realpath "$0")")"
fail() { echo "$*" >&2; exit 1; }
k=$(uname -r)
name=thinkpad-ipu7
version=1.0
pkg=$name/$version
src=/usr/src/$name-$version
ko=/lib/modules/$k/updates/dkms/intel_ipu7_isys.ko.zst
cert=/var/lib/shim-signed/mok/MOK.der
key=${cert%.der}.priv
pending=/sys/firmware/efi/efivars/MokNew-605dab50-e046-4300-abb6-3dd810dd8b23
contains_cert() {
    python3 -I - "$cert" "$1" <<'PY'
from pathlib import Path
import sys
der = Path(sys.argv[1]).read_bytes()
sys.exit(0 if der and der in Path(sys.argv[2]).read_bytes() else 1)
PY
}
enrolled() { contains_cert /sys/firmware/efi/mok-variables/MokListRT; }
selected() {
    local path
    path=$(modinfo -k "$k" -n intel_ipu7_isys)
    echo "Selected driver for $k is $path"
    [[ $path -ef $ko ]] || fail "The DKMS override is not selected."
    ./verify-module.sh "$ko" "$k" "$cert" || fail "Module or signing key mismatch."
    modinfo -F signer "$ko"
}
[[ $# -eq 1 ]] || fail "Usage: sudo bash ipu7/dkms/setup.sh --install|--check|--remove"
[[ $EUID == 0 ]] || fail "Run with sudo from a desktop terminal."
[[ $(cat /sys/class/dmi/id/product_name) == 21V8* && $(uname -m) == x86_64 ]] ||
    fail "Unexpected machine."
exec 9>/run/lock/thinkpad-ipu7-dkms.lock
flock -n 9 || fail "Another IPU7 DKMS setup is running."

rebuild_initrd() {
    local target=$1 image=$2
    (
        set -euo pipefail
        umask 077
        exec 8>/run/lock/thinkpad-ipu7-boot-firmware.lock
        flock -x 8
        [[ -s $image && ! -L $image ]] || fail "Expected a regular boot image at $image."
        backup=$(mktemp -d "$(dirname -- "$image")/.thinkpad-ipu7-dkms.XXXXXX")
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
        update-initramfs -u -k "$target"
        [[ -s $image ]]
        lsinitrd "$image" >/dev/null
        restore=false
    )
}

# Avoid rebuilding unrelated boot images. Check all installed kernels on removal.
refresh_image() {
    local target=$1 image=/boot/initrd.img-$1 listing dropin=/etc/dracut.conf.d/60-thinkpad-ipu7-firmware.conf
    [[ -f $image ]] || return 0
    listing=$(lsinitrd "$image") || fail "Could not inspect $image."
    if grep -Eq '/intel[-_]ipu7[-_]isys\.ko(\..*)?$' <<< "$listing"; then
        if [[ $target == "$k" && -f $dropin && ! -L $dropin ]] &&
            cmp -s -- ../60-thinkpad-ipu7-firmware.conf "$dropin"; then
            bash ../boot-firmware.sh --rebuild
        else
            rebuild_initrd "$target" "$image"
        fi
    fi
}
case $1 in
    --remove)
        shopt -s nullglob
        modules=(/lib/modules/*/updates/dkms/intel_ipu7_isys.ko.zst)
        dkms remove "$pkg" --all
        for file in "${modules[@]}"; do
            target=${file#/lib/modules/}
            refresh_image "${target%%/*}"
        done
        echo "Removed $pkg. The source copy and shared Ubuntu signing key remain. Restart to switch drivers."
        exit 0 ;;
    --install|--check) ;;
    *) fail "Expected --install, --check or --remove." ;;
esac
mokutil --sb-state | grep -Fx 'SecureBoot enabled' || fail "Expected Secure Boot to be enabled."
if [[ $1 == --check ]]; then
    selected
    dkms status "$pkg" -k "$k"
    enrolled || fail "Machine key is not enrolled yet. Rerun --install if enrollment was skipped."
    [[ -r /sys/module/intel_ipu7_isys/srcversion ]] || fail "The camera module is not loaded."
    [[ $(cat /sys/module/intel_ipu7_isys/srcversion) == "$(modinfo -F srcversion "$ko")" ]] ||
        fail "The running driver differs from the selected module. Restart and check again."
    echo "Patched IPU7 capture driver is running with the machine key enrolled."
    exit 0
fi

# Use the same compatibility criteria for the initial install and later updates.
kernelver=$k arch=$(uname -m) dkms_tree=/var/lib/dkms
source ./dkms.conf
[[ $k =~ $BUILD_EXCLUSIVE_KERNEL ]] || fail "No compatible override for $k. Check stock IPU7 revisions and headers."
[[ -t 0 ]] || fail "Use a terminal for local password entry."
bash ../boot-firmware.sh --check
if ! command -v dkms >/dev/null; then
    apt-get install --no-install-recommends --no-remove -y dkms
fi

stage=$(mktemp -d /usr/src/.thinkpad-ipu7.XXXXXXXX)
trap 'rm -rf -- "$stage"' EXIT
./prepare.sh "$stage/source"
if [[ -e $src || -L $src ]]; then
    [[ -d $src && ! -L $src ]] && diff -qr --no-dereference "$stage/source" "$src" ||
        fail "Existing DKMS source differs. Review $src before proceeding."
else
    mv -T "$stage/source" "$src"
fi
[[ -z $(find "$src" \( ! -user root -o -perm /022 -o -type l \) -print -quit) ]] ||
    fail "Unsafe permissions or links in DKMS source."
if [[ ! -e $cert && ! -e $key && ! -L $cert && ! -L $key ]]; then
    update-secureboot-policy --new-key
fi
[[ -s $cert && -s $key && ! -L $key && ! -L $cert && $(stat -c %u:%a "$key") == 0:600 ]] ||
    fail "Check Ubuntu's machine key pair and root-only private key permissions."
openssl x509 -inform DER -in "$cert" -noout -ext extendedKeyUsage | grep -Fq '1.3.6.1.4.1.2312.16.1.2' ||
    fail "Expected a module-only signing certificate."
cmp -s <(openssl pkey -in "$key" -pubout) <(openssl x509 -inform DER -in "$cert" -noout -pubkey) ||
    fail "Ubuntu machine key pair does not match."
openssl x509 -inform DER -in "$cert" -noout -subject -fingerprint -sha1
if [[ ! -e $dkms_tree/$pkg/source ]]; then
    dkms add "$pkg"
fi
[[ $dkms_tree/$pkg/source -ef $src ]] || fail "Unexpected DKMS source."
if [[ ! -e $ko ]]; then
    dkms build "$pkg" -k "$k"
    ./verify-module.sh "$dkms_tree/$pkg/$k/$arch/module/${ko##*/}" "$k" "$cert" ||
        fail "DKMS build failed verification."
fi
if ! enrolled; then
    if [[ ! -e $pending ]]; then
        echo "Choose a temporary enrollment password (8-16 letters and digits). Enter it twice here."
        mokutil --import "$cert"
    fi
    [[ -r $pending ]] && contains_cert "$pending" || fail "Expected enrollment request missing. Review mokutil --list-new."
    echo "Machine key enrollment is pending."
fi
dkms install "$pkg" -k "$k"
selected
refresh_image "$k"
echo "Installation verified on disk. The current session keeps its running driver."
if ! enrolled; then
    echo "At restart, choose Enroll MOK, inspect the certificate below, then Continue, Yes and enter the temporary password."
    openssl x509 -inform DER -in "$cert" -noout -subject -fingerprint -sha1
fi
echo "After restarting, run sudo bash ipu7/dkms/setup.sh --check from the project directory."
