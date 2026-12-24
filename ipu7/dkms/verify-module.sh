#!/bin/bash
# DKMS may continue past a signing failure. Refuse to install such a build.
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C
ko=${1:?Specify the DKMS module}
k=${2:?Specify the target kernel}
cert=${3:-/var/lib/shim-signed/mok/MOK.der}
stock=/lib/modules/$k/kernel/drivers/staging/media/ipu7/intel-ipu7-isys.ko.zst
[[ $(modinfo -F srcversion "$stock") == BBA403B7CAFDF4F80D95AC3 ]]
[[ $(modinfo -F name "$ko") == intel_ipu7_isys ]]
[[ $(modinfo -F srcversion "$ko") == 9C21AD0BB0155D24C79B707 ]]
[[ $(modinfo -F vermagic "$ko") == "$(modinfo -F vermagic "$stock")" ]]
[[ $(modinfo -F alias "$ko") == "$(modinfo -F alias "$stock")" ]]
modprobe --show-modversions "$ko" | awk '
    NR == FNR { crc[$2] = $1; next }
    $1 != crc[$2] { print "Incompatible symbol", $2; bad = 1 }
    $2 == "ipu7_dma_sync_sgtable" { sync_found = 1 }
    END { exit (bad || !sync_found) }
' "/lib/modules/$k/build/Module.symvers" -
serial=$(openssl x509 -inform DER -in "$cert" -noout -serial)
key=$(modinfo -F sig_key "$ko")
[[ -n $key && ${key//:/} == "${serial#serial=}" && -n $(modinfo -F signer "$ko") ]] ||
    { echo "IPU7 module was not signed by the expected machine key." >&2; exit 1; }
