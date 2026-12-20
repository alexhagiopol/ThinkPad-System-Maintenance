# Durable IPU7 camera fix for Ubuntu 26.04

Ubuntu's package log shows that a pending Dracut update rebuilt the boot
image during the Mozc installation on December 18. At the next boot, the
Intel IPU7 driver failed with `ENOENT` while requesting
`intel/ipu/ipu7ptl_fw.bin`. Ubuntu's copy of that firmware was still
present on the root filesystem. Binding the driver after boot restored
1080p streaming. The earlier workaround installed an initramfs-tools hook,
but Dracut owns `update-initramfs` on this machine. Use Dracut's own
configuration to include the firmware in future images.
[Ubuntu bug 2168147](https://bugs.launchpad.net/ubuntu/+source/linux-oem-7.0/+bug/2168147)

## Commit 1 — Include Panther Lake IPU7 firmware in Dracut images

- Add a repo-managed Dracut drop-in under `ipu7/`. When installed in
  `/etc/dracut.conf.d/`, it should add the Panther Lake IPU7 firmware
  from Ubuntu's `linux-firmware-intel-graphics` package. The current
  path is `/usr/lib/firmware/intel/ipu/ipu7ptl_fw.bin.zst`.
- Use Dracut's file inclusion setting. Handle permitted firmware filename
  variants so that a change in package compression does not break future
  boot image builds. Require the firmware to be present during setup and
  verify its inclusion independently after each build.
- Validate inclusion in a temporary image using the installed Dracut
  version before changing `/boot`. Inspect it with `lsinitrd` and
  confirm the expected firmware file is present. Preserve Ubuntu's driver
  selection and Secure Boot settings.
  [Dracut configuration reference](https://dracut-ng.github.io/dracut/man/dracut.conf.5.html)

## Commit 2 — Install, verify, and roll back the boot repair

- Replace the earlier uncommitted initramfs-tools workaround with a
  dedicated installer and status check. Confirm the target ThinkPad, the
  Intel PCI ID, the packaged firmware, and Dracut before installing.
- Preserve the existing boot image as a rollback copy. Install the drop-in
  with root ownership, rebuild only the running kernel's image through
  Ubuntu's normal command, and verify the new image with `lsinitrd`
  before asking for a reboot. A failed build or missing firmware should
  fail the install and restore the preinstall image and configuration.
- Remove the obsolete installed hook only if it matches the earlier local
  workaround. Exercise repeat installation and rollback. Keep the live
  driver rebind as a separate recovery command for the current session,
  and preserve the existing signed capture driver and color profile.

## Commit 3 — Document recovery and verify across reboots

- Update the root README and the IPU7 recovery guide with the symptom,
  installer, status check, reboot test, and rollback. Explain that the
  firmware inclusion fix also applies when using the stock driver on
  newer kernels. The signed capture patch remains kernel-specific.
- On this ThinkPad, boot without the live recovery command. Check that the
  driver binds and the boot journal has no IPU7 firmware-load error. Test
  GNOME Camera at 1080p, then check the WhatsApp Web camera preview in
  Brave with GNOME Camera closed.
- Trigger another normal image rebuild, verify the firmware is still
  included, and repeat the reboot check. Record the tested kernel and
  Dracut versions. Report any checks still pending.

## Push to GitHub

Review the staged changes and diff, confirm the local commits sit on the
current `origin/master`, and push with `git push origin master`. Verify
that GitHub's branch SHA matches local `HEAD`. If the remote has advanced,
reconcile it before pushing. Do not force-push or add firmware binaries to
the repository.
