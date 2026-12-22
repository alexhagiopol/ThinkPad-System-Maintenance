# ThinkPad system maintenance

## What’s customized on this ThinkPad

- **Terminal and Codex.** Ubuntu opens a patched Ghostty with smooth touchpad scrolling, even with text selected, and the dark Catppuccin Mocha theme. Codex starts in inline mode so its transcript scrolls smoothly in Ghostty.
- **Desktop shortcuts.** The Copilot key opens Activities Overview, just like the Windows key. Ctrl+Left and Ctrl+Right switch workspaces.
- **VS Code.** Built-in AI features are disabled, the right sidebar starts hidden, and Ctrl+Shift+C copies text.
- **Brave.** Private and Tor windows are disabled, and the browser policy installs LeechBlock NG.
- **Scrolling.** Mos adjusts touchpad scrolling and adds glide to an external mouse wheel.
- **Camera.** A Dracut drop-in loads the camera firmware at boot. A signed IPU7 driver patch fixes capture on the matching kernel. libcamera 0.8.0 and a custom color and exposure profile handle image processing in PipeWire.

This project holds the configuration and build sources for the ThinkPad’s customizations. See [the original audit](audit.md) for the initial hardware checks.

| Area | Edit or maintain here | How it takes effect |
|---|---|---|
| Ghostty | [Build and launcher](ghostty-pixel-scroll/README.md), [preferences](ghostty-pixel-scroll/config.ghostty) | The shell command, desktop entry, and Ghostty config link here. The current build is selected by the current symlink in the Ghostty folder. |
| Default terminal | [Ubuntu terminal preference](desktop/ubuntu-xdg-terminals.list) | Ubuntu reads a link at ~/.config/ubuntu-xdg-terminals.list. |
| Codex inline mode | [Codex launcher](ghostty-pixel-scroll/codex-inline.sh) | ~/.local/bin/codex links here and invokes the current official Codex binary. |
| GNOME shortcuts | [Shortcut settings](desktop/gnome-settings.sh) | GNOME stores shortcuts in dconf. Run the script with --check to verify or --apply from the desktop session to restore them. |
| VS Code | [User settings and shortcuts](desktop/vscode/) | The VS Code user files link here. If an editor replaces a symlink on save, the verification script reports the mismatch. |
| Brave | [Managed policy](desktop/brave/private-windows-and-leechblock.json) | Brave reads the root-owned copy under /etc/brave/policies/managed. Apply changes to that file with sudo install. |
| Camera | [libcamera build and tuning](libcamera/README.md), [IPU7 driver](ipu7/README.txt) | The libcamera config and login timing override link here. The version switch and profile selector generate the active files from sources in this project. Installed binaries and the signed kernel override use their regular runtime paths. |

Run the following to check the links, installed camera files, active profile, Brave policy, and GNOME shortcuts.

    bash ~/projects/ThinkPad-System-Maintenance/verify.sh

That check does not restart services. The Ghostty source archives are under ghostty-pixel-scroll/inputs. Zig caches and build outputs are generated from those inputs. Keep the active build and the previous working build for rollback. Ubuntu still updates its stock Ghostty package through APT.

## Recover on a fresh ThinkPad

These steps recreate the project’s maintenance configuration on an **x86-64 ThinkPad X1 Carbon Gen 14 (Lenovo 21V8)** running **Ubuntu 26.04 LTS with GNOME**. The saved desktop entry and camera config use the original login and path, `/home/hagiopol/projects/ThinkPad-System-Maintenance`. Use that path for a like-for-like restore. For a different login, adjust the absolute paths in the Ghostty desktop entry and the libcamera configuration before restoring links.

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

From the project directory, run the link installer once. It saves any files it replaces under `~/.thinkpad-settings-backup.*`.

```bash
bash desktop/restore-links.sh --apply
bash desktop/restore-links.sh --check
```

The script links Ghostty’s command, desktop entry, theme config, and Ubuntu’s default-terminal preference to the project. It also links the Codex launcher and VS Code settings. If a shell was open before installation, run `hash -r` in Bash so it looks up the commands again.

**Ghostty.** The committed build selected by `ghostty-pixel-scroll/current` includes the touchpad scroll patch and the fix for completed text selections. The linked config selects Catppuccin Mocha. Verify the launch paths, then open a new window with **Ctrl+Alt+T**. Run `seq 200`, highlight some lines, release the mouse button, and scroll with two fingers. [Ubuntu’s default terminal documentation](https://ubuntu.com/desktop/docs/en/26.04/how-to/change-the-default-terminal/)

```bash
command -v ghostty
xdg-terminal-exec --print-cmd
ghostty +validate-config
ghostty +show-config | grep '^theme ='
```

To rebuild the same patched version from the committed source, use the matching Ubuntu build dependencies and run the following. The checkout under `build-src` already has both scroll patches applied. Keep the previous build until the new one passes the touchpad check.

```bash
cd ghostty-pixel-scroll
sudo apt-get --no-install-recommends --no-remove build-dep \
  "$PWD/inputs/ghostty_1.3.0~us1-0ubuntu1.2.dsc"
(
  cd build-src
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

**Codex.** The linked `codex-inline.sh` passes `tui.alternate_screen="never"` to the official binary. Open a new Ghostty window, run `codex`, and verify that the transcript scrolls like shell history. To continue an existing thread in inline mode, exit it and use `codex resume --last` from the same directory.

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
bash gpu-camera.sh --check
```

If the simulation passes and shows missing capture packages, run `bash gpu-camera.sh install`. The script checks the machine type and hardware IDs before installing. If those checks fail, use the Ubuntu packages for the actual hardware. Open GNOME Camera to test stock capture. The desktop link installer also restored the WirePlumber login timing override.

On this ThinkPad with Dracut, run `sudo bash ipu7/boot-firmware.sh --install` to include Ubuntu's IPU7 firmware in the boot image. The installer verifies the image before you reboot. See the [IPU7 recovery guide](ipu7/README.txt) for the boot-image check, live recovery, and rollback.

If video streams but still shows the capture artifacts, and the machine is running **exactly `7.0.0-48-generic`**, follow the [IPU7 driver guide](ipu7/README.txt). Run `bash ipu7/repair.sh` from your desktop terminal and follow the enrollment prompts. After enrolling the certificate and rebooting, run the installer again to install the override, then reboot and run `bash ipu7/repair.sh --check`. The script checks the stock module revision and Secure Boot state and verifies the shipped signature. The original signing key was discarded. For any newer kernel, test the stock driver and leave the old override unused. [Ubuntu Secure Boot documentation](https://documentation.ubuntu.com/security/security-features/platform-protections/secure-boot/)

### 6. Restore camera processing and tuning

These steps restore the saved 0.8.0 camera pipeline for **PipeWire 1.6.2**. Check `pipewire --version` first. If the installed minor version differs, use the stock camera pipeline until the plugin has been rebuilt and tested against that PipeWire version.

Install the build dependencies on Ubuntu, then build as your regular user.

```bash
sudo apt install --no-install-recommends build-essential meson ninja-build \
  pkgconf python3-ply libyaml-dev libudev-dev libssl-dev libevent-dev \
  libdrm-dev libegl-dev libgles-dev libepoxy-dev libspa-0.2-dev \
  libpipewire-0.3-dev libyuv-dev libgbm-dev \
  libgstreamer1.0-dev libgstreamer-plugins-base1.0-dev

bash libcamera/rebuild-system.sh
install -D -m 0600 libcamera/tuning/warm.yaml \
  ~/.config/libcamera/ipa/softisp/imx471.yaml
```

The `warm.yaml` file restores the warmer color balance, brightness boost, and lens shading correction. Close camera apps and calls, then run `bash libcamera/switch.sh enable` to select the rebuilt plugin in PipeWire and WirePlumber. The restart briefly interrupts audio. Open GNOME Camera and check the live feed at 1920 × 1080, including color, highlights, and moving subjects. Check the journal for libcamera 0.8.0 and the IMX471 tuning file. Use `bash libcamera/switch.sh rollback` to return to Ubuntu’s camera plugin. The rebuilt installation has its own checksum manifest because the original binaries were built on a different install.

### 7. Verify the recovered setup

```bash
bash verify.sh
```

This checks the full saved setup and expects the optional Brave policy and libcamera build to be installed. If you chose the stock camera pipeline or skipped Brave, check the other components independently with `bash desktop/restore-links.sh --check`, `bash desktop/gnome-settings.sh --check`, and `ghostty +validate-config`. For a live check, confirm that **Ctrl+Alt+T** opens the patched Ghostty, the Copilot key opens Activities Overview, and GNOME Camera shows a usable feed.

## Mos

See the [scrolling app guide](Mos/README.md) to restore the launcher, build the touchpad filter, and install the wheel service on Ubuntu 26.04.
