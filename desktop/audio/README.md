# ThinkPad 3.5 mm line-out

On the X1 Carbon Gen 14 (21V8) with Ubuntu 26.04, the CS42L45 codec can detect a 3.5 mm aux cable as **LineOut Stereo**. Ubuntu’s CS42L45 audio profile uses the headphone jack control for playback availability. With the cable in line-out mode, the desktop can keep routing sound to the speakers even though the codec detected the cable. [Kernel line-out patch](https://git.kernel.org/broonie/sound/c/9a871be8288c) · [ALSA audio profile](https://github.com/alsa-project/alsa-ucm-conf/blob/master/ucm2/sof-soundwire/cs42l45.conf)

The user service exposes **3.5 mm Line Out** when the codec selects stereo line-out and removes the option when it leaves that mode. In automatic selection, Line Out ranks above the built-in speakers and below Bluetooth playback. You can also select an available output explicitly in **Settings → Sound**. Ordinary wired headphones and headsets continue using Ubuntu’s jack handling.

From the project root in the GNOME session, restore the desktop links and enable the service.

```bash
bash desktop/restore-links.sh --apply
systemctl --user daemon-reload
systemctl --user enable --now thinkpad-line-out.service
```

Plug in the cable and check that **3.5 mm Line Out** appears in Sound or in `wpctl status`. Unplug it and check that the option disappears and playback returns to another available output. To inspect the service, run `journalctl --user -u thinkpad-line-out.service -b`.

To return to Ubuntu’s audio handling, or once Ubuntu provides a working native line-out route, run `systemctl --user disable --now thinkpad-line-out.service`.
