#!/bin/bash
# Recover the live camera from the desktop session with camera apps and calls closed.
set -euo pipefail

device=0000:00:05.0
pci="/sys/bus/pci/devices/$device"
driver=/sys/bus/pci/drivers/intel-ipu7
firmware=/usr/lib/firmware/intel/ipu/ipu7ptl_fw.bin
fail() { printf '%s\n' "$*" >&2; exit 1; }

[[ $EUID != 0 ]] || fail 'Run this script from your desktop terminal without sudo.'
[[ $(< /sys/class/dmi/id/product_name) == 21V8* ]] || fail 'This repair is for the 21V8 ThinkPad.'
[[ $(< "$pci/vendor") == 0x8086 && $(< "$pci/device") == 0xb05d ]] || fail 'Expected Intel Panther Lake IPU missing.'
[[ -s $firmware || -s $firmware.zst || -s $firmware.xz ]] ||
    fail 'Firmware missing on disk. Check the linux-firmware-intel-graphics package.'

sudo modprobe intel_ipu7
if [[ ! -L $pci/driver ]]; then
    printf '%s\n' "$device" | sudo tee "$driver/bind" >/dev/null
fi
[[ $pci/driver -ef $driver ]] || fail 'The Intel IPU7 driver did not bind.'
sudo udevadm settle --timeout=15
sudo modprobe intel_ipu7_isys
[[ -r /sys/module/intel_ipu7_isys/srcversion ]] || fail 'The IPU7 capture driver did not load.'
printf 'Capture driver source version %s\n' "$(< /sys/module/intel_ipu7_isys/srcversion)"
systemctl --user restart pipewire.service wireplumber.service
