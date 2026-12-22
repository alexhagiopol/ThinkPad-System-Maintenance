#!/usr/bin/python3 -I
"""Apply a limited set of settings to the upstream mouse wheel service."""

from pathlib import Path
import fcntl
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import tomllib

CONFIG = Path("/etc/smooth-scroll/smooth-scroll.toml")
SERVICE = "smooth-scroll.service"
SYSTEMCTL = "/usr/bin/systemctl"
INTERNAL_POINTERS = (
    "GXTP5400:00 27C6:0F97 Mouse",
    "GXTP5400:00 27C6:0F97 Touchpad",
    "TPPS/2 Synaptics TrackPoint",
)


def set_top_level_values(source, options):
    """Keep comments, other options, and per-window profiles intact."""
    tomllib.loads(source)
    first_table = re.search(r"(?m)^\s*\[", source)
    stop = first_table.start() if first_table else len(source)
    root, tables = source[:stop], source[stop:]
    for key, value in options.items():
        setting = f"{key} = {value}"
        pattern = rf"(?m)^[ \t]*{re.escape(key)}[ \t]*=[^\n]*"
        if re.search(pattern, root):
            root = re.sub(pattern, lambda _: setting, root, count=1)
        else:
            root = f"{root.rstrip()}\n{setting}\n" if root else f"{setting}\n"
    result = root.rstrip() + "\n\n" + tables.lstrip("\n")
    parsed = tomllib.loads(result)
    for key, value in options.items():
        if parsed.get(key) != tomllib.loads(f"{key} = {value}")[key]:
            raise ValueError(f"Unable to set root option {key}")
    return result


def exclude_internal_devices(source):
    parsed = tomllib.loads(source)
    rules = parsed.get("device_filter_rules", [])
    if parsed.get("device_filter_mode", 0) != 0:
        raise ValueError("Mouse smoothing requires the default deny mode for device filters.")
    names = [name for name in INTERNAL_POINTERS if {"name": name} not in rules]
    if not names:
        return source
    additions = ", ".join("{ name = " + json.dumps(name) + " }" for name in names)
    if "device_filter_rules" not in parsed:
        return set_top_level_values(source, {"device_filter_rules": f"[{additions}]"})
    start = re.search(r"(?m)^[ \t]*device_filter_rules[ \t]*=[ \t]*\[", source)
    if not start:
        raise ValueError("Unable to safely extend the existing device filter rules.")
    result = source[:start.end()] + "\n    " + additions + "," + source[start.end():]
    if tomllib.loads(result).get("device_filter_rules") != [{"name": name} for name in names] + rules:
        raise ValueError("Unable to safely exclude the built-in pointers.")
    return result


def write_config(path, content, mode):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     prefix=".mos-", delete=False) as stream:
        stage = Path(stream.name)
        try:
            os.fchmod(stream.fileno(), mode)
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
            stage.replace(path)
        finally:
            stage.unlink(missing_ok=True)


def systemctl(*args, check=True):
    return subprocess.run([SYSTEMCTL, *args], check=check, timeout=25)


def apply(distance, braking):
    installed = CONFIG.lstat()
    if not stat.S_ISREG(installed.st_mode) or installed.st_uid != 0:
        raise ValueError("Expected a regular system-owned Smooth Scroll config.")
    old = CONFIG.read_text(encoding="utf-8")
    # Use the fixed distance mode. Keep wheel modifiers available for zoom
    # and switch off additional mouse-button actions in the global profile.
    new = set_top_level_values(exclude_internal_devices(old), {
        "wheel_passthrough": "false",
        "smooth_mode": "1",
        "wheel_tick_distance": str(distance),
        "min_deceleration": str(braking),
        "max_deceleration": str(max(braking, int(tomllib.loads(old).get("max_deceleration", 6000)))),
        "free_spin_button": "0",
        "drag_view_button": "0",
        "auto_scroll_button": "0",
        "direct_mode_toggle_key": "0",
    })
    old_mode = stat.S_IMODE(installed.st_mode)
    was_active = systemctl("is-active", "--quiet", SERVICE, check=False).returncode == 0
    was_enabled = systemctl("is-enabled", "--quiet", SERVICE, check=False).returncode == 0
    write_config(CONFIG, new, old_mode)
    try:
        if not was_enabled:
            systemctl("enable", SERVICE)
        systemctl("restart", SERVICE)
        systemctl("is-active", "--quiet", SERVICE)
    except (subprocess.SubprocessError, OSError):
        write_config(CONFIG, old, old_mode)
        if not was_enabled:
            systemctl("disable", SERVICE, check=False)
        systemctl("restart" if was_active else "stop", SERVICE, check=False)
        raise


def main(args):
    if os.geteuid() != 0:
        raise ValueError("Administrator approval is required for the mouse wheel service.")
    with open("/run/lock/mos-for-ubuntu-wheel.lock", "w", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if args == ["off"]:
            systemctl("disable", "--now", SERVICE)
        elif len(args) == 3 and args[0] == "apply":
            distance, braking = int(args[1]), int(args[2])
            if not 40 <= distance <= 240 or not 300 <= braking <= 6000:
                raise ValueError("Mouse wheel settings are outside the supported range.")
            apply(distance, damping)
        else:
            raise ValueError("Expected off or apply with wheel distance and braking.")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
