X1 Carbon Gen 14 · 21V8 · Ubuntu 26.04 · 7.0.0-48-generic only

The IMX471 tuning profile is already active for this user. It is independent of the kernel module.
To revert the colors, move ~/.config/libcamera/ipa/simple/imx471.yaml out of that directory,
then close GNOME Camera and run systemctl --user restart pipewire.service wireplumber.service.
This will briefly interrupt audio.

The capture fix is a locally built adaptation of the proposed IPU7 synchronization patch.
https://lists.openwall.net/linux-kernel/2026/08/24/2233
Ubuntu source 7.0.0-48.48, changes in sync.diff, build and check log in build.log.
The module is signed with a one-use module-only certificate. The private key was discarded.
Do not disable Secure Boot or enroll an unrelated certificate.

The installer now restores permissions on the two camera override directories and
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
   A newer kernel uses its own stock camera driver. Do not pin an old kernel for this fix.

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
the rebuild fails or the new image lacks the firmware. The drop-in applies to
future Dracut builds. Secure Boot and the selected capture driver stay enabled
as configured. The separate signed capture patch applies only to its matching
kernel.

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
terminal. Audio pauses when the media services restart.

   bash ipu7/restore-firmware.sh

Ubuntu bug report
https://bugs.launchpad.net/ubuntu/+source/linux-oem-7.0/+bug/2168147
