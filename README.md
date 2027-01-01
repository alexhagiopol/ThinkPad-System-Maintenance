# ThinkPad system maintenance

This repository contains the desktop configuration, camera fixes and [recovery instructions](#recover-on-a-fresh-thinkpad) for a Lenovo ThinkPad X1 Carbon Gen 14 (21V8). The [original hardware audit](audit.md) records the initial setup.

## Machine status through December 28, 2026

Ubuntu 26.04.1 LTS is running `7.0.0-56-generic` with Secure Boot enabled, BIOS 1.19 and embedded controller N4OHT43W (1.13).

| Area | Verified result |
|---|---|
| Display | Intermittent horizontal streaks recurred at 60 Hz. The saved internal panel mode is 2880 × 1800 at 60 Hz. |
| Camera | GNOME Camera streamed at 1920 × 1080. The motion test showed clean video without ghosting, colored streaks or flicker. |
| Driver | The signed `thinkpad-ipu7/1.0` DKMS module is loaded. The original override remains available on `7.0.0-48-generic`. |
| Image processing | PipeWire 1.6.2 uses the local libcamera 0.8.0 plugin and `warm-highlights`. |
| Audio | Headphone playback passed a silent stereo test after a service restart interrupted Lollypop. The built-in microphone is detected. |
| Power | Intermittent charging indicators recurred with the 100 W StarTech. UPower logged 22 brief changes to discharging on the morning of December 28. |

See the [December 28 follow-up](display-charging-2026-12-28.md) for the current display and charging tests, kernel and firmware fixes, and Fedora comparison.

### Built-in display investigation

On December 24, occasional horizontal bands appeared in Brave and Ghostty on the Samsung ATNA40HQ09-0 OLED at fixed 120 Hz. The first reports came the day after Ubuntu upgraded the kernel from `7.0.0-48-generic` to `7.0.0-56-generic`. There was no reliable trigger.

No bands appeared during a one-minute trial at 60 Hz, several more minutes at 60 Hz or the first few minutes back at 120 Hz. Resolution stayed at 2880 × 1800 with 200% scaling. Intel Panel Replay and selective fetch were active at both rates. Variable refresh was off. The logs showed no new graphics faults during the comparison. The selective fetch warning at startup also appeared on the older kernel.

The December 28 recurrence at 60 Hz makes a one-boot test with Panel Replay disabled the next comparison. See the [December 24 display investigation](display-2026-12-24.md) for the original driver findings.

### Camera investigation

The kernel update left the original capture fix on the older kernel. Both Ubuntu’s camera pipeline and the local libcamera build showed fragments of earlier frames on moving objects. Reapplying the IPU7 buffer synchronization fix through DKMS cleared the artifacts. After enrollment and reboot, the running driver matched the signed build (`9C21AD0BB0155D24C79B707`). The firmware loaded and the IMX471 sensor registered. The same sensor crop warnings appeared on the older working kernel.

DKMS rebuilds and signs the module on compatible Ubuntu `7.0.0-*-generic` updates. It checks the packaged IPU7 capture and core revisions and the required kernel symbol. It skips the legacy kernel and incompatible targets. **After a kernel update**, run the [driver checks](#checks-and-maintenance) and repeat the motion test. If the packaged driver changes, test it before adapting the patch. See the [IPU7 guide](ipu7/README.txt) for enrollment, source provenance and rollback.

The earlier `warm` profile washed out bright areas. The selected [warm-highlights profile](libcamera/tuning/warm-highlights.yaml) preserves its color balance and corner correction, reduces the brightness multiplier from 1.5 to 1.2 and gives bright areas more weight when limiting exposure. See the [tuning guide](libcamera/README.md) for the settings and how to switch back.

### Audio after the camera change

Restarting PipeWire at 20:13 stopped Lollypop playback. PipeWire, PipeWire PulseAudio and WirePlumber recovered. A five-second silent GStreamer test through the same PulseAudio interface reached both headphone channels at 48 kHz. The hardware playback counter advanced and PipeWire reported zero errors. The test covered routing and data flow. Audible quality and microphone capture were not tested.

**Finish calls and pause playback before switching profiles.** Some apps need playback restarted manually. To save a profile without interrupting audio, use `bash libcamera/tuning/select.sh warm-highlights --stage`. It takes effect the next time the media services start.

### USB-C charging investigation

- **Incorrect status.** With nothing connected on `7.0.0-48-generic`, Linux reported charging at 0 W while stored energy fell from 47.79 to 47.34 Wh in four minutes. The indication cleared after the update and reboot. The new kernel includes an [ACPI battery fix](https://lkml.iu.edu/2610.1/15464.html). The test could not separate the effects of the fix and the reboot.
- **Power loss.** The Lenovo 65 W adapter initially dropped out after nine seconds on `7.0.0-56-generic`. The Apple 20 W and StarTech 65 W tests both showed sustained charging. After the power-button reset, the Lenovo adapter passed a same-port reconnect test at 94% battery. Energy rose from 54.38 to 54.78 Wh over 96 seconds. That lower-load test leaves the original cause open.
- **December 23 evening boot.** All three USB-C ports registered. Battery energy rose from 53.82 to 54.08 Wh between 20:17:28 and 20:18:20 EST. USB-C power query errors and kernel warnings recurred during this boot. If the indicator looks wrong, compare `/sys/class/power_supply/BAT0/energy_now` over several minutes.
- **Fixes to track.** An [upstream USB-C initialization change](https://github.com/torvalds/linux/commit/2542613815381e090d5036d5751ab5e2fd9f8b07) retries the `PPM init failed` error seen on earlier boots. [Lenovo identified EC 44W](https://github.com/fwupd/firmware-lenovo/issues/658#issuecomment-7933419599) as a fix for incorrect connector detection. Its effect on this laptop’s charging remains untested.

See the [charging measurements and reset test](charging-2026-12-23.md) and [Ubuntu bug 2160496](https://bugs.launchpad.net/bugs/2160496).

## Desktop configuration

| Area | Edit or maintain here | How it takes effect |
|---|---|---|
| Ghostty | [Build and launcher](ghostty-pixel-scroll/README.md), [preferences](ghostty-pixel-scroll/config.ghostty) | The `current` symlink selects the patched build with smooth scrolling and Catppuccin Mocha. |
| Default terminal | [Ubuntu terminal preference](desktop/ubuntu-xdg-terminals.list) | Ubuntu reads the link at `~/.config/ubuntu-xdg-terminals.list`. |
| Codex | [Portable preferences](desktop/codex/config.example.toml), [inline launcher](ghostty-pixel-scroll/codex-inline.sh) | The user config keeps Ghostty scrollback working even if a Codex update replaces the launcher. |
| GNOME shortcuts | [Shortcut settings](desktop/gnome-settings.sh) | Copilot opens Activities Overview. Ctrl+Left and Ctrl+Right switch workspaces. |
| VS Code | [User settings and shortcuts](desktop/vscode/) | Built-in AI features are disabled, the right sidebar starts hidden and Ctrl+Shift+C copies text. |
| Brave | [Managed policy](desktop/brave/private-windows-and-leechblock.json) | The policy disables private and Tor windows and installs LeechBlock NG. |
| Mos | [App and backends](Mos/README.md) | GNOME Shell loads the touchpad filter for this account. Smooth Scroll Linux handles external mouse wheels through a system service. |
| 3.5 mm line-out | [Audio setup](desktop/audio/README.md) | A user service exposes the analog output when the codec detects a stereo line-out cable. |
| Camera | [libcamera build and tuning](libcamera/README.md), [IPU7 driver](ipu7/README.txt) | Dracut includes IPU7 firmware in the boot image. DKMS builds from a root-owned source copy. The profile selector copies the selected YAML into the user configuration. |

### Using the audio outputs

Plug an aux cable into the ThinkPad to add **3.5 mm Line Out** to **Settings → Sound → Output**. Unplug it to remove that output. You can choose **Speaker** or a connected Bluetooth device at any time, even while the aux cable is plugged in. When WirePlumber chooses automatically, Bluetooth playback has priority over line-out, and line-out has priority over the internal speakers. WirePlumber remembers output selections you make in Sound Settings.

The line-out service starts at sign-in and reconnects the stereo path if PipeWire rebuilds the audio graph. Regular wired headphones and headsets use Ubuntu’s headphone and headset outputs. The audio guide covers first-time setup, updating the service after a pull, and disabling it if Ubuntu starts providing the line-out route itself. [Audio setup and recovery](desktop/audio/README.md)

## Checks and maintenance

Run commands from the project root. `bash verify.sh` checks the desktop links first, then the camera files, active profile, Brave policy, GNOME shortcuts and Mos installation.

**After a Codex update**, `verify.sh` may report that `~/.local/bin/codex` now points directly to the standalone binary. The check covers the launcher link only. With `alternate_screen = "never"` under `[tui]` in the user config, both launchers preserve Ghostty scrollback. See [Codex terminal scrolling](ghostty-pixel-scroll/README.md#codex-terminal-scrolling).

The running IPU7 override and boot image have separate checks. The DKMS check verifies the selected module, signing key, enrollment and running driver. On `7.0.0-48-generic` use `bash ipu7/repair.sh --check` for the older override. `boot-firmware.sh --check` compares the copy in the current boot image with the installed firmware.

```bash
sudo bash ipu7/dkms/setup.sh --check
sudo bash ipu7/boot-firmware.sh --check
```

Run the repository tests from the project directory. The maintenance tests cover rollback, boot firmware, DKMS source preparation and simulated kernel updates. They require `cpio` and `lsinitrd`. The audio tests cover repeated jack changes, stereo routing and recovery with simulated audio services. The Mos tests cover the touchpad filter and wheel helper.

```bash
python3 tests/maintenance.py
python3 -B -m unittest discover -s tests -p 'test_line_out.py'
bash Mos/tests/touchpad-settings.sh
/usr/bin/python3 Mos/tests/wheel-settings.py
```

The patched Ghostty build, Ubuntu source archives, and port scripts live under `ghostty-pixel-scroll/`. The two port scripts reproduce the custom source from the Ubuntu archives in `inputs/`. Keep a previous working build when testing a rebuild. [Ghostty build and update guide](ghostty-pixel-scroll/README.md)

## Recover on a fresh ThinkPad

These steps recreate the project’s maintenance configuration on an **x86-64 ThinkPad X1 Carbon Gen 14 (Lenovo 21V8)** running **Ubuntu 26.04 LTS with GNOME**. The saved desktop entry, camera config, and fallback `libcamera/installed.sha256` use the original login and path, `/home/hagiopol/projects/ThinkPad-System-Maintenance`. Use that path for a like-for-like restore. For a different login, adjust the absolute paths in the Ghostty desktop entry and the libcamera configuration before restoring links (and rebuild libcamera to generate `installed.local.sha256`).

User documents, app profiles, SSH keys, credentials, and firmware settings are separate from this repo. Sign in to apps again and restore personal data from its own backup.

### 1. Install Ubuntu and clone the project

Install Ubuntu updates and use Lenovo or Ubuntu’s firmware update tools for the new machine. Reboot as needed. The audit contains observations from the original machine. Use it as a checklist to recheck storage, display, microphone, speakers, and graphics.

Once GitHub SSH access is set up, clone with the upstream submodules.

```bash
sudo apt update
sudo apt install git ghostty xdg-terminal-exec
mkdir -p ~/projects
git clone --recurse-submodules \
  git@github.com:alexhagiopol/ThinkPad-System-Maintenance.git \
  ~/projects/ThinkPad-System-Maintenance
cd ~/projects/ThinkPad-System-Maintenance
git submodule status --recursive
```

If the parent repo is already cloned, run `git submodule update --init --recursive`. The parent records specific revisions of libcamera, PipeWire, and the reference Ghostty fork. A leading space in `git submodule status` indicates that the checked-out revision matches the recorded commit.

### 2. Restore Ghostty, Codex, and VS Code

Install the [standalone Codex CLI](https://developers.openai.com/codex/cli) and the [Ubuntu package for VS Code](https://code.visualstudio.com/docs/setup/linux). The Codex wrapper expects the standalone binary at `~/.codex/packages/standalone/current/bin/codex`.

**Codex preferences.** On a fresh installation, run this from the project root before starting Codex. It creates a private copy of the [portable settings](desktop/codex/config.example.toml) and refuses to overwrite an existing file.

```bash
(
  umask 077
  mkdir -p "$HOME/.codex"
  cp --update=none-fail -T desktop/codex/config.example.toml "$HOME/.codex/config.toml"
)
```

If `~/.codex/config.toml` already exists, merge the settings you want into the matching sections. Place the model and reasoning effort before the first table header. For smooth scrolling alone, set `alternate_screen = "never"` under `[tui]` and restart Codex. The template also saves the terminal title, sidebar width and rate-limit notice preference.

Keep the live config separate from Git. Codex can add local project paths, trust decisions and onboarding state to it. To save future changes, edit only the portable preferences in the template. Sign in separately on each machine. [Codex configuration guide](https://developers.openai.com/codex/config-basic)

**Desktop links.** From the project directory, run the link installer. It checks the source files and prepares the destination directories before replacing links. Files it replaces are saved under `~/.thinkpad-settings-backup.*`.

```bash
bash desktop/restore-links.sh --apply
bash desktop/restore-links.sh --check
```

The script links Ghostty’s command, desktop entry, theme config, and Ubuntu’s default-terminal preference to the project. It also links the Codex launcher and VS Code settings. If a shell was open before installation, run `hash -r` in Bash so it looks up the commands again.

**3.5 mm line-out.** On the ThinkPad, enable the [line-out service](desktop/audio/README.md) after restoring the links.

**Ghostty.** The build selected by `ghostty-pixel-scroll/current` preserves fractional mouse-wheel distances and supports smooth touchpad scrolling with a completed selection. The linked config selects Catppuccin Mocha. Verify the launch paths, then open a new window with **Ctrl+Alt+T**. Run `seq 200`, highlight some lines, release the mouse button, and scroll with two fingers. With Mos wheel smoothing enabled, turn the mouse wheel one click and check that the scroll distance feels normal. [Ubuntu’s default terminal documentation](https://ubuntu.com/desktop/docs/en/26.04/how-to/change-the-default-terminal/)

```bash
command -v ghostty
xdg-terminal-exec --print-cmd
ghostty +validate-config
ghostty +show-config | grep '^theme ='
```

To rebuild the same version, use the matching Ubuntu build dependencies and run the following. Keep the previous build until the touchpad and mouse-wheel checks pass.

```bash
cd ghostty-pixel-scroll
sudo apt-get --no-install-recommends --no-remove build-dep \
  "$PWD/inputs/ghostty_1.3.0~us1-0ubuntu1.2.dsc"
dpkg-source -x inputs/ghostty_1.3.0~us1-0ubuntu1.2.dsc build-src
(
  cd build-src
  python3 ../port.py
  python3 ../port-vscode-input.py
  ZIG_GLOBAL_CACHE_DIR="$PWD/debian/zig-cache" zig0.15 build \
    -Dcpu=baseline -Doptimize=ReleaseFast -Dpie=true \
    -fsys=freetype -fsys=harfbuzz -fsys=fontconfig -fsys=libpng -fsys=zlib \
    --prefix "$PWD/../recovery-build"
)
GHOSTTY_RESOURCES_DIR="$PWD/recovery-build/share/ghostty" \
  "$PWD/recovery-build/bin/ghostty" --gtk-single-instance=false \
  --class=com.mitchellh.ghostty.PixelScrollTest
# After the test passes, select the build and reopen Ghostty.
ln -sfnT recovery-build current
cd ..
```

For a later Ubuntu Ghostty revision, see the [patch and rebuild notes](ghostty-pixel-scroll/README.md). Ubuntu’s packaged build remains available at `/usr/bin/ghostty`.

**VS Code.** Open a new window after linking the settings. Check that the right sidebar starts hidden and Copilot Chat is disabled. Select some text in an editor and press **Ctrl+Shift+C**. It should copy the text without opening a separate terminal. The linked [settings](desktop/vscode/settings.json) and [keybindings](desktop/vscode/keybindings.json) record the exact changes.

### 3. Restore GNOME keyboard shortcuts

Run the settings script in a terminal in your GNOME session. It binds the Copilot key to Activities Overview and **Ctrl+Left** and **Ctrl+Right** to workspace switching. The Copilot binding uses the keycode verified on this ThinkPad model. Press Copilot and the Windows key separately to check that each opens the overview, then test both workspace shortcuts.

```bash
bash desktop/gnome-settings.sh --apply
bash desktop/gnome-settings.sh --check
```

### 4. Restore Brave’s private-window policy and LeechBlock

Install [Brave’s official Ubuntu package](https://brave.com/linux/) and apply the policy. Quit and reopen Brave. In `brave://policy`, verify that `IncognitoModeAvailability` is `1` and `TorDisabled` is `true`. In `brave://extensions`, verify that **LeechBlock NG** is installed. Restore or set up your blocking schedules separately. [Brave’s Linux policy documentation](https://support.brave.app/hc/en-us/articles/360039248271-Group-Policy)

```bash
sudo install -D -m 0644 desktop/brave/private-windows-and-leechblock.json \
  /etc/brave/policies/managed/private-windows-and-leechblock.json
```

For other apps used on the original workstation, use the official installation guides for [1Password](https://support.1password.com/install-linux/), [Proton VPN](https://protonvpn.com/support/linux-vpn-debian-ubuntu), and [RapidRAW](https://www.getrapidraw.com/docs/getting-started/installation). Ubuntu packages `lollypop` and `vlc` are available through APT. If you install Flatpak for the first time during the current GNOME session, sign out and back in so GNOME can discover its launchers.

### 5. Restore camera capture

```bash
cd ~/projects/ThinkPad-System-Maintenance
bash gpu-camera.sh --simulate
```

If the simulation passes and shows missing capture packages, run `bash gpu-camera.sh install`. The script checks the machine type and hardware IDs and targets the running kernel. Then run `bash gpu-camera.sh --check` and open GNOME Camera to test stock capture. The desktop link installer also restores the WirePlumber login timing override.

On this ThinkPad with Dracut, run `sudo bash ipu7/boot-firmware.sh --install` to include Ubuntu’s IPU7 firmware in the boot image. The installer checks the archive against the installed firmware and restores the previous image if the rebuild fails. The recovery guide covers live recovery and rollback. [IPU7 recovery guide](ipu7/README.txt)

If moving objects leave colored streaks or fragments of earlier frames, see the [IPU7 guide](ipu7/README.txt). On `7.0.0-56-generic` and compatible kernels, install the matching headers and run the installer from a desktop terminal. The installer creates or reuses Ubuntu’s machine signing key. The private key stays on the laptop.

```bash
sudo apt install build-essential "linux-headers-$(uname -r)"
sudo bash ipu7/dkms/setup.sh --install
```

Follow the [Ubuntu Secure Boot](https://documentation.ubuntu.com/security/security-features/platform-protections/secure-boot/) enrollment prompts on the first restart. Run the checks above and repeat the motion test. Kernel updates rebuild the fix automatically when the IPU7 source revisions and headers match. A changed driver needs a fresh stock camera test. For `7.0.0-48-generic` use the legacy instructions in the IPU7 guide.

### 6. Restore camera processing and tuning

These steps restore the libcamera **0.8.0** pipeline for **PipeWire 1.6.2**. Check `pipewire --version` first. If the linked version differs from `1.6.2`, use the stock camera pipeline until a matching plugin is available.

Install the build dependencies on Ubuntu, then build as your regular user.

```bash
sudo apt install --no-install-recommends build-essential meson ninja-build \
  pkgconf python3-ply libyaml-dev libudev-dev libssl-dev libevent-dev \
  libdrm-dev libegl-dev libgles-dev libepoxy-dev libspa-0.2-dev \
  libpipewire-0.3-dev libyuv-dev libgbm-dev \
  libgstreamer1.0-dev libgstreamer-plugins-base1.0-dev

bash libcamera/rebuild-system.sh
install -D -m 0600 libcamera/tuning/warm-highlights.yaml \
  ~/.config/libcamera/ipa/softisp/imx471.yaml
```

The rebuild verifies a staged installation before replacing the active one and keeps a copy of the previous build. The `warm-highlights.yaml` profile retains the warm color balance and lens shading correction while reducing exposure in bright scenes.

Close camera apps, finish calls and pause audio before running `bash libcamera/switch.sh enable`. It selects the rebuilt plugin for both PipeWire and WirePlumber and restores their prior settings if the restart fails. Open GNOME Camera and check the 1920 × 1080 feed for color, highlights, and motion. Use `bash libcamera/switch.sh rollback` to return to Ubuntu’s camera plugin. [Camera build and tuning guide](libcamera/README.md)

### 7. Restore Mos scrolling

Install the backends, then open **Mos** from the app launcher. Enable the touchpad filter and sign out and back in. Adjust the two-finger scrolling settings in Mos. To enable mouse smoothing, plug in a mouse and use **Apply and enable** in the Mouse wheel section.

```bash
bash Mos/install-backends.sh
```

After updating the wheel helper source, refresh the installed copy with `bash Mos/install-backends.sh --wheel-helper-only`. Use `bash Mos/diagnose-scroll.sh --sample` to check the touchpad factor inside GNOME. [Mos setup and diagnostics](Mos/README.md)

### 8. Verify the recovered setup

```bash
bash verify.sh
```

See [checks and maintenance](#checks-and-maintenance) for the separate kernel checks and what to do if a Codex update changes the launcher. If you skipped some customizations, check the others independently with `bash desktop/restore-links.sh --check`, `bash desktop/gnome-settings.sh --check`, `ghostty +validate-config`, and `bash Mos/diagnose-scroll.sh`. For a live check, confirm that **Ctrl+Alt+T** opens the patched Ghostty, the Copilot key opens Activities Overview, and GNOME Camera shows a usable feed.
