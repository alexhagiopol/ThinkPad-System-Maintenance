#!/bin/bash
# Prepare an independent source tree. DKMS must never build from the user's checkout as root.
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C
umask 022
cd "$(dirname "$(realpath "$0")")"
dest=${1:?Supply an absolute path to a new source directory}
[[ $dest == /* ]]
archive=ipu7-7.0.0-56.56.tar.xz
echo "b098d83226b515597743a10da8a0e62222a16d84484bd55f49329aa823c46a93  $archive" | sha256sum -c
mkdir "$dest"
tar -xJf "$archive" --no-same-owner -C "$dest"
python3 -I ../sync.py "$dest/ipu7-isys-queue.c"
sed -n '/^intel-ipu7-isys-objs/,$p' "$dest/Makefile" > "$dest/Kbuild"
grep -q 'intel-ipu7-isys.o$' "$dest/Kbuild"
install -m 0644 dkms.conf "$dest/"
install -m 0755 verify-module.sh "$dest/"
