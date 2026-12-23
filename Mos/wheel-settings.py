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
import time
import tomllib

CONFIG = Path("/etc/smooth-scroll/smooth-scroll.toml")
SERVICE = "smooth-scroll.service"
SYSTEMCTL = "/usr/bin/systemctl"
LOCK = "/run/mos-for-ubuntu-wheel.lock"
INTERNAL_POINTERS = {
    "GXTP5400:00 27C6:0F97 Mouse": (0x27C6, 0x0F97),
    "GXTP5400:00 27C6:0F97 Touchpad": (0x27C6, 0x0F97),
    "TPPS/2 Synaptics TrackPoint": (0x0002, 0x000A),
}


def set_top_level_values(source, options):
    """Update the managed keys and verify the other TOML values survived."""
    expected = tomllib.loads(source)
    first_table = re.search(r"(?m)^[ \t]*\[\[?[ \t]*[A-Za-z0-9_\x27\x22-]", source)
    stop = first_table.start() if first_table else len(source)
    root, tables = source[:stop], source[stop:]
    for key, value in options.items():
        setting = f"{key} = {value}"
        expected[key] = tomllib.loads(setting)[key]
        pattern = rf"(?m)^[ \t]*{re.escape(key)}[ \t]*=[^\n#]*(?P<comment>#[^\n]*)?"
        if re.search(pattern, root):
            root = re.sub(pattern, lambda match: setting + (
                "  " + match["comment"] if match["comment"] else ""
            ), root, count=1)
        else:
            root = f"{root.rstrip()}\n{setting}\n" if root else f"{setting}\n"
    result = root.rstrip() + "\n\n" + tables.lstrip("\n")
    if tomllib.loads(result) != expected:
        raise ValueError("Unable to update wheel settings without changing other TOML values.")
    return result


def exclude_internal_devices(source):
    expected = tomllib.loads(source)
    rules = expected.get("device_filter_rules", [])
    mode = expected.get("device_filter_mode", 0)
    if not isinstance(rules, list) or any(not isinstance(rule, dict) for rule in rules):
        raise ValueError("The mouse device filter rules are invalid.")
    if type(mode) is not int or mode not in (0, 1):
        raise ValueError("The mouse device filter mode is invalid.")
    if mode == 1:
        if not rules:
            raise ValueError("The mouse allowlist is empty.")
        for rule in rules:
            for name, (vendor, product) in INTERNAL_POINTERS.items():
                if (rule.get("name", name) == name and rule.get("vendor_id", vendor) == vendor
                        and rule.get("product_id", product) == product):
                    raise ValueError(f"The mouse allowlist includes the built-in device {name}.")
        return source

    additions = [{"name": name} for name in INTERNAL_POINTERS if {"name": name} not in rules]
    if not additions:
        return source
    serialized = ", ".join("{ name = " + json.dumps(rule["name"]) + " }" for rule in additions)
    if "device_filter_rules" not in expected:
        return set_top_level_values(source, {"device_filter_rules": f"[{serialized}]"})
    start = re.search(r"(?m)^[ \t]*device_filter_rules[ \t]*=[ \t]*\[", source)
    if not start:
        raise ValueError("Unable to safely extend the existing device filter rules.")
    result = source[:start.end()] + "\n    " + serialized + "," + source[start.end():]
    expected["device_filter_rules"] = additions + rules
    if tomllib.loads(result) != expected:
        raise ValueError("Unable to safely exclude the built-in pointers.")
    return result


def updated_config(source, distance, braking):
    maximum = tomllib.loads(source).get("max_deceleration", 6000)
    if type(maximum) not in (int, float) or not 100 <= maximum <= 60000:
        raise ValueError("Smooth Scroll's maximum deceleration is outside its supported range.")
    # Use the fixed-distance mode and leave the upstream zoom modifiers intact.
    return set_top_level_values(exclude_internal_devices(source), {
        "wheel_passthrough": "false",
        "smooth_mode": "1",
        "wheel_tick_distance": str(distance),
        "min_deceleration": str(braking),
        "max_deceleration": str(max(braking, maximum)),
        "free_spin_button": "0",
        "drag_view_button": "0",
        "auto_scroll_button": "0",
        "direct_mode_toggle_key": "0",
    })


def write_config(path, content, metadata):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     prefix=".mos-", delete=False) as stream:
        stage = Path(stream.name)
        try:
            os.fchown(stream.fileno(), metadata.st_uid, metadata.st_gid)
            os.fchmod(stream.fileno(), stat.S_IMODE(metadata.st_mode))
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
            stage.replace(path)
        finally:
            stage.unlink(missing_ok=True)


def systemctl(*args):
    result = subprocess.run([SYSTEMCTL, *args], text=True, capture_output=True, timeout=25)
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(detail or f"systemctl {args[0]} failed for {SERVICE}.")
    return result.stdout


def service_state():
    properties = ("ActiveState", "UnitFileState", "MainPID", "NRestarts")
    output = systemctl("show", SERVICE, *(f"--property={name}" for name in properties))
    state = dict(line.split("=", 1) for line in output.splitlines() if "=" in line)
    if any(name not in state for name in properties):
        raise RuntimeError("Could not read the Smooth Scroll service status.")
    return state


def service_snapshot():
    state = service_state()
    if state["UnitFileState"] not in ("enabled", "enabled-runtime", "disabled"):
        raise RuntimeError(f"The wheel service is {state['UnitFileState'] or 'unavailable'}.")
    if state["ActiveState"] not in ("active", "inactive", "failed"):
        raise RuntimeError("The wheel service is already changing state. Try again shortly.")
    return state


def check_started():
    # Type=simple may report active while the daemon is still parsing its config.
    first = service_state()
    time.sleep(1)
    current = service_state()
    if (first["ActiveState"] != "active" or current["ActiveState"] != "active"
            or first["MainPID"] == "0" or first["MainPID"] != current["MainPID"]
            or first["NRestarts"] != current["NRestarts"]):
        raise RuntimeError("Smooth Scroll did not stay running. Check journalctl -u smooth-scroll.service.")


def disable_on_boot():
    systemctl("disable", SERVICE)
    if service_state()["UnitFileState"] == "enabled-runtime":
        systemctl("disable", "--runtime", SERVICE)


def restore_service(previous):
    current = service_state()
    if current["UnitFileState"] != previous["UnitFileState"]:
        if previous["UnitFileState"] == "enabled":
            systemctl("enable", SERVICE)
        elif previous["UnitFileState"] == "enabled-runtime":
            disable_on_boot()
            systemctl("enable", "--runtime", SERVICE)
        else:
            disable_on_boot()
    if previous["ActiveState"] == "active":
        systemctl("restart", SERVICE)
        check_started()
    else:
        systemctl("stop", SERVICE)


def apply(distance, braking):
    installed = CONFIG.lstat()
    if not stat.S_ISREG(installed.st_mode) or installed.st_uid != 0:
        raise ValueError("Expected a regular system-owned Smooth Scroll config.")
    old = CONFIG.read_bytes().decode("utf-8")
    new = updated_config(old, distance, braking)
    previous = service_snapshot()
    changed = old != new
    if changed:
        write_config(CONFIG, new, installed)
    try:
        systemctl("restart", SERVICE)
        check_started()
        if previous["UnitFileState"] != "enabled":
            systemctl("enable", SERVICE)
        if service_state()["UnitFileState"] != "enabled":
            raise RuntimeError("Could not enable Smooth Scroll for future boots.")
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        try:
            if changed:
                write_config(CONFIG, old, installed)
            restore_service(previous)
        except (OSError, RuntimeError, subprocess.SubprocessError) as rollback:
            raise RuntimeError(f"{error}\nRollback failed. {rollback}") from error
        raise RuntimeError(f"{error}\nPrevious wheel settings restored.") from error


def turn_off():
    previous = service_snapshot()
    try:
        systemctl("stop", SERVICE)
        disable_on_boot()
        state = service_state()
        if state["ActiveState"] != "inactive" or state["UnitFileState"] != "disabled":
            raise RuntimeError("Could not turn off the Smooth Scroll service.")
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        try:
            restore_service(previous)
        except (OSError, RuntimeError, subprocess.SubprocessError) as rollback:
            raise RuntimeError(f"{error}\nRollback failed. {rollback}") from error
        raise


def main(args):
    if os.geteuid() != 0:
        raise ValueError("Administrator approval is required for the mouse wheel service.")
    if args == ["off"]:
        operation = turn_off
        values = ()
    elif len(args) == 3 and args[0] == "apply":
        distance, braking = int(args[1]), int(args[2])
        if not 40 <= distance <= 240 or not 300 <= braking <= 6000:
            raise ValueError("Mouse wheel settings are outside the supported range.")
        operation = apply
        values = (distance, braking)
    else:
        raise ValueError("Expected off or apply with wheel distance and braking.")

    fd = os.open(LOCK, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    with os.fdopen(fd, "r+b") as lock:
        metadata = os.fstat(fd)
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != 0:
            raise ValueError("Expected a system-owned wheel settings lock.")
        fcntl.flock(lock, fcntl.LOCK_EX)
        operation(*values)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
