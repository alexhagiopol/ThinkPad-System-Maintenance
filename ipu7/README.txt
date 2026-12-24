X1 Carbon Gen 14 · 21V8 · Ubuntu 26.04

The IMX471 tuning profile is independent of the kernel module. The current
profile is warm-highlights. See libcamera/README.md for profile selection
and how to defer the media service restart during playback or calls.

The capture fix is a locally built adaptation of the proposed IPU7 synchronization patch.
https://lists.openwall.net/linux-kernel/2026/08/24/2233

Persistent capture fix with DKMS
--------------------------------

After the update to 7.0.0-56-generic, moving objects left streaks and ghost
images with both stock and custom libcamera. The running kernel had Ubuntu's
original capture module. The signed DKMS replacement restored clean motion
at 1920 x 1080 after enrollment and reboot. The expected running module
source ID is 9C21AD0BB0155D24C79B707.

1. From the project root in a desktop terminal, run

   sudo apt install build-essential "linux-headers-$(uname -r)"
   sudo bash ipu7/dkms/setup.sh --install

   This checks the Dracut firmware setup described below and needs the
   running kernel's headers. Ubuntu keeps its module signing key under
   /var/lib/shim-signed/mok with MOK.priv readable only by root. The public
   certificate can also authorize other modules signed by this machine.
   Never copy the private key into this project.

2. If prompted, set a temporary enrollment password and record the displayed
   certificate fingerprint. Restart and choose Enroll MOK. Use View key to
   check the name and fingerprint. Choose Continue, Yes, enter that temporary
   password and reboot. If enrollment was skipped, Secure Boot may block
   camera capture. Rerun --install to request enrollment again.

3. Check activation after restart or a kernel update.

   sudo bash ipu7/dkms/setup.sh --check
   sudo bash ipu7/boot-firmware.sh --check

   Open GNOME Camera in daylight and move a hand against a plain background
   for 30 seconds. Check for colored dashes and fragments of previous frames.

4. To return all DKMS-managed kernels to their packaged drivers, run

   sudo bash ipu7/dkms/setup.sh --remove

   Restart. This leaves the machine key, source copy and separate -48 override
   in place. The key may be in use by other DKMS modules.

The root-owned source copy in /usr/src/thinkpad-ipu7-1.0 is independent of
this checkout. Ubuntu's DKMS hooks rebuild and sign it on matching 7.0.0
generic kernels with headers. The package skips -48, changed IPU7 capture
or core source IDs, and missing sync exports. A new driver may already fix
the issue. Test it before reviewing the patch for another kernel series.

Source provenance
-----------------

dkms/ipu7-7.0.0-56.56.tar.xz contains the unmodified Intel IPU7 capture
sources, headers and Makefile from Ubuntu's Linux source package. Source
files retain their license notices. See dkms/COPYING for GPL version 2.
Reproduce the archive with

   bash ipu7/dkms/pack.sh /path/to/linux-source-7.0.0_7.0.0-56.56_all.deb

https://archive.ubuntu.com/ubuntu/pool/main/l/linux/linux-source-7.0.0_7.0.0-56.56_all.deb

pack.sh checks the Ubuntu package SHA-256. prepare.sh checks the archive,
applies sync.py once and creates a Kbuild for the capture driver alone.

Legacy capture fix for 7.0.0-48-generic only
---------------------------------------------

Ubuntu source 7.0.0-48.48, changes in sync.diff, build and check log in build.log.
The module is signed with a one-use module-only certificate. The private key was discarded.
Do not disable Secure Boot or enroll an unrelated certificate.

The legacy installer restores permissions on the two camera override directories and
regenerates unreadable module indexes before checking the enrolled certificate.
To perform only that permission repair without MOK enrollment or driver installation, run
   bash ~/projects/ThinkPad-System-Maintenance/ipu7/repair.sh --permissions-only

1. From a normal Terminal run
   bash ~/projects/ThinkPad-System-Maintenance/ipu7/repair.sh
   This asks sudo to request key enrollment. Set a temporary MOK password.
2. Restart. Select Enroll MOK and inspect the certificate before confirming.
   Expected name is ThinkPad IPU7 7.0.0-48 capture fix
   SHA1 displayed by some firmware is 4A:CD:2B:74:1C:D9:40:CB:19:7B:5A:2C:D8:A4:21:C6:8A:9F:03:59
   SHA256 is E6:31:D5:BF:2D:13:73:26:B1:0A:8C:6C:31:A5:89:43:FA:5A:E1:9F:4D:31:6D:04:0E:00:F6:D9:EA:5E:8C:72
   Select Continue, Yes, enter the temporary password, then reboot.
3. Run the same command again to install the module alongside Ubuntu's original. Restart.
4. Run bash ~/projects/ThinkPad-System-Maintenance/ipu7/repair.sh --check
   Expected running source ID 9C21AD0BB0155D24C79B707.
   Open GNOME Camera. Check a neutral sheet of paper in diffuse daylight.
   Move a hand against a plain background for 30 seconds to test for colored dashes.
5. To remove this driver override, run
   bash ~/projects/ThinkPad-System-Maintenance/ipu7/repair.sh --undo
   Follow its note about optional certificate removal and restart.
   Avoid pinning an old kernel for this fix.

Restore firmware to the Dracut boot image
-----------------------------------------

If GNOME Camera and browsers both lose the camera after boot, look for
ipu7ptl_fw.bin and error -2 in the kernel journal.

   journalctl -b -k -g 'ipu7ptl_fw.bin'

Ubuntu 26.04 can load the IPU7 driver before the root filesystem is
available. The camera firmware may be installed on disk but absent from
the boot image. On a 21V8 ThinkPad with the Panther Lake IPU7, install
the Dracut drop-in from the root of this repository.

   sudo bash ipu7/boot-firmware.sh --install

The installer saves the current image during the update and restores it if
the rebuild fails or the new image lacks a matching copy of the installed firmware. The drop-in applies to
future Dracut builds. Secure Boot and the selected capture driver stay enabled
as configured. Each signed capture module is built for a specific kernel.

Check the current image before rebooting.

   sudo bash ipu7/boot-firmware.sh --check

After reboot, check that GNOME Camera streams at 1920 × 1080. Close it and
check the WhatsApp Web preview in Brave. For a second persistence check,
rebuild the image, verify its contents, and repeat the reboot test.

   sudo bash ipu7/boot-firmware.sh --rebuild
   sudo bash ipu7/boot-firmware.sh --check

To remove the local Dracut drop-in and rebuild with Ubuntu's defaults, use

   sudo bash ipu7/boot-firmware.sh --undo

To recover a camera that failed during the current boot, close any active
calls and camera apps before running the live recovery from a normal desktop
terminal. Restarting media services can stop audio playback.

   bash ipu7/restore-firmware.sh

Ubuntu bug report
https://bugs.launchpad.net/ubuntu/+source/linux-oem-7.0/+bug/2168147
