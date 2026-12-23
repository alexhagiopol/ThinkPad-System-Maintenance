#!/usr/bin/env bash
# Verify the complete camera build before replacing the active installation.
source "$(dirname -- "${BASH_SOURCE[0]}")/env.sh"
[[ $EUID != 0 ]] || { echo 'Run the camera build as your desktop user.' >&2; exit 1; }
parent=$(dirname -- "$prefix")
mkdir -p -- "$parent"
exec 9>"$parent/.thinkpad-camera-build.lock"
flock -x 9
[[ ! -L $prefix && ( ! -e $prefix || -d $prefix ) ]] || {
    printf 'Unexpected installation path: %s\n' "$prefix" >&2
    exit 1
}

stage=$(mktemp -d "$parent/.thinkpad-camera-install.XXXXXX")
retain_stage=false
trap 'if ! $retain_stage; then rm -rf -- "$stage"; fi' EXIT
export DESTDIR="$stage"
staged_prefix="$stage$prefix"
meson install -C build --no-rebuild
bash plugin.sh
LD_LIBRARY_PATH="$staged_prefix/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
    build/src/apps/ipa-verify/ipa_verify "$staged_prefix/lib/libcamera/ipa/ipa_softisp.so"
(
    cd -- "$staged_prefix"
    find . -type f ! -name installed.local.sha256 -print0 | sort -z |
        xargs -0r sha256sum > installed.local.sha256
    sha256sum --quiet -c installed.local.sha256
)

if [[ -d $prefix ]]; then
    # Exchange on the same filesystem so the runtime path always exists.
    # Retain the previous installation for recovery.
    retain_stage=true
    if ! mv --exchange --no-copy -T -- "$staged_prefix" "$prefix"; then
        retain_stage=false
        exit 1
    fi
    printf 'Previous camera build saved at %s\n' "$staged_prefix"
else
    mv -T -- "$staged_prefix" "$prefix"
fi
