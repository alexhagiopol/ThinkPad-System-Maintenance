# Ghostty pixel scrolling

This directory holds the patched Ubuntu Ghostty 1.3.0 build, the Ubuntu source archives in `inputs/`, the port scripts, and its launcher. The current symlink selects the build used by launch.sh. Run run-test.sh to open the verified build with a separate test window and logging.

Both ~/.local/bin/ghostty and ~/.local/share/applications/com.mitchellh.ghostty.desktop link here. Ubuntu’s terminal preference still selects the Ghostty desktop ID. The local desktop file opens the patched binary even when an Ubuntu Ghostty process is already running.

For an update, obtain the new Ubuntu source and its build dependencies. Run port.py and port-vscode-input.py from the unpacked source directory. Their checks stop if the source has changed around the patch. Build into a separate directory with the matching Zig toolchain and test the result before repointing current. For the current Ubuntu source, the build command is

    ZIG_GLOBAL_CACHE_DIR="$PWD/debian/zig-cache" zig0.15 build -Dcpu=baseline -Doptimize=ReleaseFast -Dpie=true -fsys=freetype -fsys=harfbuzz -fsys=fontconfig -fsys=libpng -fsys=zlib --prefix /absolute/path/to/new-build

Ubuntu continues to update /usr/bin/ghostty through APT. To use the packaged version, invoke /usr/bin/ghostty directly. To restore it as the desktop and shell default, remove the two symlinks above.

The scrolling patch uses Ubuntu Ghostty's original precision-scroll gain.
It retains pixel-smooth rendering and the fix for scrolling with completed
text selections. The Mos touchpad setting applies before Ghostty receives
the scroll event. When Mos splits a mouse wheel click into smaller events,
Ghostty uses each event's fractional distance for smooth scrolling and keeps
the configured distance per wheel click.

The themes and shell integration shipped with the selected build are located through its resources directory. Shared user preferences stay in ~/.config/ghostty.

## Codex terminal scrolling

The desktop link installer points `~/.local/bin/codex` at `codex-inline.sh`. That wrapper runs the standalone binary in inline mode so the thread uses Ghostty’s scrollback.

Codex updates can replace the wrapper link with a direct link to the standalone binary. Set `alternate_screen = "never"` under `[tui]` in `~/.codex/config.toml` and restart Codex to preserve inline scrolling with either launcher. The [portable preferences](../desktop/codex/config.example.toml) include this setting. See the [restore instructions](../README.md#2-restore-ghostty-codex-and-vs-code).

The repository’s link check expects the wrapper and reports a direct link as a difference. Run `bash desktop/restore-links.sh --check` from the repository root to review all link differences before using `--apply` to restore them.
