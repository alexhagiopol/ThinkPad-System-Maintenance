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
