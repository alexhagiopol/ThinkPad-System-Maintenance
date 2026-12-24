#!/bin/bash
# Reproduce the offline source archive from Ubuntu's unmodified source package.
set -euo pipefail
export LC_ALL=C
deb=$(realpath "${1:?Supply linux-source-7.0.0_7.0.0-56.56_all.deb}")
echo "19e525c024b7d9451f8ee8359f41325e329f39b966f09931782ba9f1e2bd2dc7  $deb" | sha256sum -c
out=$(realpath "$(dirname "$0")")/ipu7-7.0.0-56.56.tar.xz
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
dpkg-deb -x "$deb" pkg
mkdir src
tar -xf pkg/usr/src/linux-source-7.0.0/linux-source-7.0.0.tar.bz2 -C src \
    --strip-components=5 --wildcards '*/drivers/staging/media/ipu7/*'
cd src
tar --owner=0 --group=0 --numeric-owner --mtime=@0 --mode=0644 -cJf "$tmp/archive" \
    Makefile *.h abi/*.h ipu7-isys*.c ipu7-fw-isys.c
install -m 0644 "$tmp/archive" "$out"
sha256sum "$out"
