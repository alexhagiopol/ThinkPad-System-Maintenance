# ThinkPad 3.5 mm line-out

On the X1 Carbon Gen 14 (21V8) with Ubuntu 26.04, the CS42L45 codec can detect a 3.5 mm aux cable as **LineOut Stereo**. Ubuntu’s CS42L45 audio profile uses the headphone jack control for playback availability. With the cable in line-out mode, the desktop can keep routing sound to the speakers even though the codec detected the cable. [Kernel line-out patch](https://git.kernel.org/broonie/sound/c/9a871be8288c) · [ALSA audio profile](https://github.com/alsa-project/alsa-ucm-conf/blob/master/ucm2/sof-soundwire/cs42l45.conf)

## Everyday use

The service adds **3.5 mm Line Out** in **Settings → Sound → Output** when the codec selects stereo line-out. If you unplug the cable, WirePlumber picks another available output. To use the built-in speakers or Bluetooth with the cable still in, select them in Sound Settings. WirePlumber remembers your preference. When it chooses automatically, Bluetooth playback ranks ahead of Line Out, followed by the built-in speakers. Ordinary wired headphones and headsets use Ubuntu’s headphone and headset outputs.

The service watches the jack and checks both stereo links while Line Out is in use. After an audio-service restart or a device change, it brings Line Out back when the analog device is available. If a newer Ubuntu audio profile exposes an available native output for the same jack, the service leaves routing to Ubuntu.

## Setup and updates

From the project root in the GNOME session, restore the desktop links and enable the service.

```bash
bash desktop/restore-links.sh --apply
systemctl --user daemon-reload
systemctl --user enable --now thinkpad-line-out.service
```

After pulling an update to this service, reload and restart it from your GNOME session. Sound through the aux cable may pause briefly.

```bash
systemctl --user daemon-reload
systemctl --user restart thinkpad-line-out.service
```

## Verification and rollback

Plug in the cable and check that **3.5 mm Line Out** appears. Switch to **Speaker** or a connected Bluetooth device and check that playback follows your selection. Unplug the cable and confirm that **3.5 mm Line Out** disappears. `wpctl status` shows the active output. `journalctl --user -u thinkpad-line-out.service -b` shows service restarts and reported errors.

To disable the workaround, run `systemctl --user disable --now thinkpad-line-out.service`. WirePlumber will select from the audio outputs Ubuntu provides.

Run the unit tests from the repository root with `python3 -B -m unittest discover -s tests -p 'test_line_out.py'`. The tests use simulated jack events and PipeWire objects, so they can run without changing your audio session.
