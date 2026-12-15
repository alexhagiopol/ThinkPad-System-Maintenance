# ThinkPad X1 Carbon Gen 14 audit

12 December 2026 · Lenovo 21V8S0DT00 · Ubuntu 26.04.1 LTS · kernel 7.0.0-48-generic · GNOME Wayland

The laptop was charging with the lid closed and the Dell monitor active. Measurements use this boot's logs, sysfs, udev, installed firmware and package metadata. This session lacked direct access to device nodes, the desktop bus, PipeWire and administrator functions. No system settings, packages or firmware were changed. No camera or microphone data was captured and no audio was played.

## Priorities

1. **Refresh Firefox before browsing.** The installed Firefox Snap was 154.0 (revision 8763). [Mozilla lists security fixes in later versions](https://www.mozilla.org/en-US/security/known-vulnerabilities/firefox/). Close Firefox, run `sudo snap refresh firefox`, verify with `snap list firefox`, then check `snap refresh --list`. APT showed no pending upgrades on today's indexes, no held packages and no dpkg audit problems. Daily unattended upgrades are configured. Snaps have a separate update mechanism.
2. **Check signed firmware and CPU microcode.** BIOS N4OET56W 1.19 dated 2026-11-11, EC 1.13, ME 21.0.7.1616. CPU 06-cc-03, platform flag 0x80, running 0x11b. [Intel publishes 0x11d for 06-cc-03/94](https://github.com/intel/Intel-Linux-Processor-Microcode-Data-Files/releases). Ubuntu's installed and candidate intel-microcode is 3.20260210.1ubuntu2. No matching 06-cc file was present. A newer upstream release does not guarantee a Lenovo or Ubuntu offer. Run the discovery commands below in a host terminal. Review updates by device, use Lenovo or Ubuntu signed packages, keep AC connected and have the disk recovery credentials available before flashing. Recheck the active revision after reboot. Live LVFS availability remains unverified.
3. **Restore the camera pipeline** using the hardware-specific procedure below. The camera currently lacks a bound image sensor driver.
4. **Add native Intel media acceleration if you use native video applications.** No system iHD driver was installed. The Mesa Snap includes one, so Firefox may already have access. For the [Intel full-feature build](https://github.com/intel/media-driver) the optional command is `sudo apt install intel-media-va-driver-non-free vainfo`. Ubuntu also offers `intel-media-va-driver` for a free build. Choose one. Check `vainfo --display drm --device /dev/dri/renderD128` and Firefox's about:support separately. Codec support in vainfo alone cannot verify an application's use of acceleration.

```bash
fwupdmgr refresh
fwupdmgr get-updates
fwupdmgr security --no-security-fix
apt-cache policy intel-microcode
cat /sys/devices/system/cpu/cpu0/microcode/version
```

Secure Boot, kernel integrity lockdown, TPM 2.0, AppArmor, Thunderbolt DMA protection and LUKS on both data volumes were detected. No CPU vulnerability entry reported “Vulnerable”. Keep those protections in place. [Firmware manager reference](https://manpages.ubuntu.com/manpages/noble/man1/fwupdmgr.1.html)

## SSDs

| Device | Findings |
|---|---|
| Internal Micron 2650 1 TB, 7001VALN | PCIe 4.0 ×4 at full width, 64 MiB host memory buffer, about 32–34 °C. Root used 2%. |
| External WD WDS100T3X0C, 111110WD | OWC Envoy Express, 40 Gb/s Thunderbolt link, PCIe 3.0 ×2 enclosure bridge, ×4-capable SSD. About 38–40 °C. |

Three runs each read 758 MiB of system libraries through encrypted ext4 with 1 MiB O_DIRECT requests. One reader achieved 1.46, 1.53 and 1.55 GB/s. Six concurrent readers reached 5.05, 6.04 and 6.12 GB/s. Device counters confirmed about 755 MiB of physical reads per pass. These are brief file reads. [Micron rates the 1 TB model at up to 7 GB/s](https://sg.micron.com/content/dam/micron/global/public/products/product-flyer/2650-nvme-ssd-product-brief.pdf) under different conditions. No write, endurance, sustained load or random IOPS test was performed.

[OWC quotes up to 1,553 MB/s](https://www.owc.com/news/owc-announces-first-ever-thunderbolt-3-certified-bus-powered-portable-storage-enclosure-with-owc-envoy-express). A faster four-lane enclosure is the upgrade to consider for large transfers. External throughput was not measured. Its bridge recorded 14 corrected BadDLLP errors, with logged events shortly after attachment and no further increase during observation. No uncorrectable errors or NVMe I/O failures appeared. [Correctable errors recover in hardware](https://docs.kernel.org/next/PCI/pcieaer-howto.html). Compare the count before and after a large read. If it increases, try a different direct port after safely ejecting, then test another enclosure. The PCI address can change after reconnection.

```bash
grep TOTAL /sys/bus/pci/devices/0000:51:01.0/aer_dev_*
lsblk -D
```

Both encrypted paths reported zero discard capacity. Periodic TRIM cannot reach their data volumes in this state. Keep this privacy default unless you accept [disclosure of which blocks are unused](https://www.kernel.org/doc/html/latest/admin-guide/device-mapper/dm-crypt.html). No immediate need to change it on the nearly empty root volume. Full SMART health remains unknown. With nvme-cli installed, verify device names using `sudo nvme list` and read each with `sudo nvme smart-log /dev/nvme0` and `sudo nvme smart-log /dev/nvme1`. Check critical warnings, available spare, percentage used and media errors.

## CPU, memory and graphics

- Core Ultra 7 365, four performance and four low-power efficient cores. Active intel_pstate, turbo enabled, 100% maximum, balance_performance preference. Keep Balanced for everyday use. Compare Performance on AC only with a representative sustained task. Thermald exited because it detected ThinkPad DYTC lap mode support. Leave that compatibility check in place.
- SHA-256 over repeated 1 MiB buffers measured 3.55 GiB/s for 2 seconds on one P-core and 26.43 GiB/s for 7 seconds on eight cores. Median all-core samples were 4.3 GHz P and 3.4 GHz LP E, peak sampled package temperature 78 °C. Package thermal throttling stayed at 37 ms cumulative. This short test cannot establish sustained power efficiency or maximum turbo. Energy counters were restricted.
- Eight 4 GiB SK hynix devices, 8,533 MT/s rated and 7,467 MT/s configured throughout. This matches [Intel's CPU limit](https://www.intel.com/content/www/us/en/products/sku/245713/intel-core-ultra-7-processor-365-12m-cache-up-to-4-80-ghz/specifications.html). No EDAC errors. Median memory copy payload was 27.6 GB/s single-threaded and 48.44 GB/s with eight threads, each run copying 256 MiB eight times. No memory tuning indicated.
- Intel Panther Lake xe driver, Mesa 26.2.4, hardware GNOME renderer, 2.5 GHz graphics ceiling. Both graphics and media engines entered GT-C6 idle. No 3D benchmark was possible. DMC 2.33, GuC 70.58.0 and HuC 10.3.3 loaded. GSC 105.0.2.1301 falls below the kernel's build 1396 requirement for PXP protected content. Check Ubuntu linux-firmware-intel-graphics updates. One selective-fetch warning appeared at boot. Investigate if flicker or resume problems recur.
- Intel NPU firmware loaded with hardware scheduling. Intel BE211 Wi-Fi 7 firmware loaded. Intel sensor hub firmware loading logged three command failures, and USB-C cable and power queries logged errors. A 20 V, 3.25 A supply was nevertheless reported. Recheck after firmware updates if sensors, docking or charging misbehave.

## Camera, audio and displays

[Lenovo's specifications](https://psref.lenovo.com/syspool/Sys/PDF/ThinkPad/ThinkPad_X1_Carbon_Gen_14_Aura_Edition/ThinkPad_X1_Carbon_Gen_14_Aura_Edition_Spec.PDF) list multiple camera and display options. Use the local [media checks](media-check.html) after updating Firefox. Each test is opt-in. Browser settings can affect the results.

**Camera.** IPU7 firmware authenticated and found TBE20A0. Neither TBE20A0 nor TBE20A1 has an I²C driver bound. The kernel module aliases lack those matches. All 32 video nodes are raw ISYS endpoints. WirePlumber also reports a missing libcamera plugin. Installing that plugin alone cannot fix sensor binding. The exact sensor and maximum stream remain unverified. A [same-generation community report](https://gist.github.com/njpatel/10e167627b3bbc0a7c50b7db60e409e0) demonstrates 1080p30 with a custom driver. It does not establish support for this system or prove higher modes.

Follow [Ubuntu's Lenovo MIPI instructions](https://wiki.ubuntu.com/Lenovo) for 26.04. The signed Lenovo OEM source and keyring are absent here. Check the page's TPM-backed encryption caveat first. After enabling the signed source, check `sudo ubuntu-drivers list | grep -E 'libcamhal|oem-sutton'`. Use only the exact matched package set. If none matches, request 21V8 TBE20A0 support from Lenovo or Ubuntu. Avoid forcing unrelated HALs or disabling Secure Boot. The current unprivileged query only suggested intel-ipu7-dkms for the PCI controller.

After reboot check `ls -l /sys/bus/i2c/devices/*TBE*/driver` and `v4l2-ctl --list-devices` from v4l-utils. Check the processed camera with `v4l2-ctl -d /dev/videoN --list-formats-ext` using the actual node. With lid and shutter open, test 1920×1080 at 30 fps first. Check delivered frames for 30 seconds in good light, then try higher modes. Browser scaling and call bandwidth can obscure sensor limits.

**Microphone and speakers.** SOF 2.14.1.1, SoundWire, PipeWire 1.6.2 and WirePlumber 0.5.13. The dual mic array routes through CS42L45 SmartMic to capture PCM 4. Speaker playback uses PCM 2. Both loaded ALSA topology files advertise two channels at 48 kHz with 16/24/32-bit integer formats. These are interface formats. Effective mic resolution and acoustic quality require measurement. Leave the system at 48 kHz. Compare speech with and without app noise suppression. Avoid stacking multiple filters.

Both CS35L63 amps loaded DSP 2.5.4, separate channel tuning and calibration. The saved speaker route was muted at zero on both sides and the mute LED was on. Start low when unmuting. Headset jack detection logged repeated -16 errors. If switching fails, compare `wpctl status` with the headset plugged and unplugged. Check defaults via `wpctl get-volume @DEFAULT_AUDIO_SOURCE@` and `wpctl get-volume @DEFAULT_AUDIO_SINK@`. The topology decoder utility alsatplg aborted on the microphone file, so the capabilities above were independently decoded from its binary PCM fields using the installed ALSA headers.

**Display.** Samsung ATNA40HQ09-0 internal OLED advertised 2880×1800 at 120 and 60 Hz. Try 120 Hz for motion and 60 Hz on battery. Lenovo lists wide gamut, HDR and VRR for this panel class. The closed lid disabled the panel during inspection. Dell P3222QE was active on DP-1 and advertised 3840×2160 at about 60 Hz as preferred. Confirm with `gdctl show -v` in the graphical session with the lid open. Active refresh, scaling, HDR, VRR and color profiles were inaccessible. Use native resolution and adjust desktop scaling for readability. For color-critical work, profile each display independently with a colorimeter.
