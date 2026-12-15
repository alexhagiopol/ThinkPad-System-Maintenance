# ThinkPad system maintenance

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

### 2. Restore the desktop and terminal settings

Install the [official Codex CLI](https://developers.openai.com/codex/cli) using its standalone installer. The project’s Codex launcher expects `~/.codex/packages/standalone/current/bin/codex`. Install [VS Code](https://code.visualstudio.com/docs/setup/linux) and [Brave](https://brave.com/linux/) from their official Ubuntu packages if you use them.

From a terminal in your GNOME session, run:

```bash
cd ~/projects/ThinkPad-System-Maintenance
bash desktop/restore-links.sh --apply
bash desktop/gnome-settings.sh --apply
ghostty +validate-config
xdg-terminal-exec --print-cmd
codex --version
```

The link installer saves replaced local files under a separate `~/.thinkpad-settings-backup.*` directory. The committed Ghostty build selected by `current` is the previously working Linux x86-64 build. **Ctrl+Alt+T** and the `ghostty` command should open it. Keep Ubuntu’s Ghostty package installed for updates and fallback. See the [Ghostty rebuild notes](ghostty-pixel-scroll/README.md) to rebuild from source or update the patch. [Ubuntu’s default terminal documentation](https://ubuntu.com/desktop/docs/en/26.04/how-to/change-the-default-terminal/)

Restore the optional Brave policy after installing Brave, then quit and reopen the browser. The file disables private windows and installs LeechBlock NG. Set up your blocking schedules separately.

```bash
sudo install -D -m 0644 desktop/brave/private-windows-and-leechblock.json \
  /etc/brave/policies/managed/private-windows-and-leechblock.json
```

For other apps used on the original workstation, use the official installation guides for [1Password](https://support.1password.com/install-linux/), [Proton VPN](https://protonvpn.com/support/linux-vpn-debian-ubuntu), and [RapidRAW](https://www.getrapidraw.com/docs/getting-started/installation). Ubuntu packages `lollypop` and `vlc` are available through APT. If you install Flatpak for the first time during the current GNOME session, sign out and back in so GNOME can discover its launchers.

### 3. Test the stock graphics and camera setup

```bash
cd ~/projects/ThinkPad-System-Maintenance
bash gpu-camera.sh --simulate
bash gpu-camera.sh --check
```

Review the simulation before running the script in install mode. It checks the original machine type and hardware IDs and limits package changes. On a system that fails those checks, use current Ubuntu packages for the actual hardware. Test GNOME Camera before adding a custom module.

If the same camera fault is present and the machine is running **exactly `7.0.0-48-generic`**, follow the [IPU7 driver guide](ipu7/README.txt). The script checks the stock module revision and Secure Boot state, verifies the shipped signature, and walks you through MOK enrollment and module selection. The original signing key was discarded. For any newer kernel, test the stock driver and leave the old override unused. [Ubuntu Secure Boot documentation](https://documentation.ubuntu.com/security/security-features/platform-protections/secure-boot/)

### 4. Rebuild the optional camera image processor

These steps restore the saved 0.8.0 camera pipeline for **PipeWire 1.6.2**. Check `pipewire --version` first. If the installed minor version differs, use the stock camera pipeline until the plugin has been rebuilt and tested against that PipeWire version.

Install the build dependencies on Ubuntu, then build as your regular user.

```bash
sudo apt install --no-install-recommends build-essential meson ninja-build \
  pkgconf python3-ply libyaml-dev libudev-dev libssl-dev libevent-dev \
  libdrm-dev libegl-dev libgles-dev libepoxy-dev libspa-0.2-dev \
  libpipewire-0.3-dev libyuv-dev libgbm-dev \
  libgstreamer1.0-dev libgstreamer-plugins-base1.0-dev

bash libcamera/rebuild-system.sh
install -D -m 0600 libcamera/tuning/brighter.yaml \
  ~/.config/libcamera/ipa/softisp/imx471.yaml
```

Close camera apps and calls, then run `bash libcamera/switch.sh enable`. The PipeWire restart briefly interrupts audio. Verify the feed in GNOME Camera. Use `bash libcamera/switch.sh rollback` to return to Ubuntu’s camera plugin. The rebuilt installation has its own checksum manifest because the original binaries were built on a different install.

### 5. Verify the recovered setup

```bash
bash verify.sh
```

This checks the full saved setup and expects the optional Brave policy and libcamera build to be installed. If you chose the stock camera pipeline or skipped Brave, check the other components independently with `bash desktop/restore-links.sh --check`, `bash desktop/gnome-settings.sh --check`, and `ghostty +validate-config`. For a live check, confirm that **Ctrl+Alt+T** opens the patched Ghostty, the Copilot key opens Activities Overview, and GNOME Camera shows a usable feed.
