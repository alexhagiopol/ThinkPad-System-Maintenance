#!/usr/bin/python3
"""A GNOME control panel for touchpad and physical mouse scrolling."""

from pathlib import Path
import math
import os
import re
import subprocess
import tempfile
import threading
import tomllib

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk

SOURCE = Path(__file__).resolve().parent
APP_ID = "io.github.ThinkPadMaintenance.MosForUbuntu"
CONFIG = Path(GLib.get_user_config_dir())
DATA = Path(GLib.get_user_data_dir())
TOUCHPAD = CONFIG / "mos-for-ubuntu/touchpad.conf"
DROPIN = CONFIG / "systemd/user/org.gnome.Shell@.service.d/60-mos-for-ubuntu.conf"
LIBRARY = DATA / "mos-for-ubuntu/libmos-touchpad.so"
MOUSE_CONFIG = Path("/etc/smooth-scroll/smooth-scroll.toml")
MOUSE_HELPER = Path("/usr/local/libexec/mos-for-ubuntu-wheel")
WHEEL_SERVICE = "smooth-scroll.service"


def atomic_text(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     prefix=".mos-", delete=False) as stream:
        stage = Path(stream.name)
        try:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
            stage.replace(path)
        finally:
            stage.unlink(missing_ok=True)


def parse_touchpad(text):
    if not re.fullmatch(r"[ \t]*[0-9]{1,3}(?:[ \t]+[0-9]{1,3}){3,4}[ \t]*(?:\r?\n)?", text):
        raise ValueError("Invalid touchpad settings")
    fields = text.split()
    enabled, vertical, horizontal, smoothing, *requested = map(int, fields)
    if requested:
        if vertical != max(20, requested[0]):
            raise ValueError("Inconsistent touchpad distance")
        vertical = requested[0]
    if not (enabled in (0, 1) and 1 <= vertical <= 150 and
            20 <= horizontal <= 150 and 0 <= smoothing <= 65):
        raise ValueError("Touchpad settings outside their supported range")
    return bool(enabled), vertical, horizontal, smoothing


def read_touchpad():
    try:
        return parse_touchpad(TOUCHPAD.read_text())
    except (OSError, ValueError):
        return False, 70, 100, 30


def touchpad_text(enabled, vertical, horizontal, smoothing):
    # Older running filters accept only 20% and above. Keep their four
    # fields valid and give newer filters the exact value as a fifth field.
    settings = f"{int(enabled)} {max(20, vertical)} {horizontal} {smoothing}"
    if vertical < 20:
        settings += f" {vertical}"
    settings += "\n"
    parse_touchpad(settings)
    return settings


def loaded_touchpad_filter():
    """Return the status of the filter mapped into the latest user GNOME Shell."""
    try:
        installed = LIBRARY.stat()
        pid = command("/usr/bin/pgrep", "-n", "-u", str(os.getuid()), "-x", "gnome-shell").stdout.strip()
        maps = Path(f"/proc/{pid}/maps").read_text()
    except (OSError, ValueError, subprocess.SubprocessError):
        return "unknown"

    current = str(LIBRARY)
    stale = False
    for line in maps.splitlines():
        parts = line.split(maxsplit=5)
        if len(parts) < 6:
            continue
        path = parts[5]
        if path in (current, current + " (deleted)"):
            if int(parts[4]) == installed.st_ino and path == current:
                return "current"
            stale = True
    return "stale" if stale else "absent"


def read_wheel():
    try:
        data = tomllib.loads(MOUSE_CONFIG.read_text())
    except (OSError, ValueError):
        data = {}

    def within_limits(key, default, minimum, maximum):
        value = data.get(key)
        if type(value) not in (int, float) or not minimum <= value <= maximum or not math.isfinite(value):
            return default
        return round(value)

    return (within_limits("wheel_tick_distance", 120, 40, 240),
            within_limits("min_deceleration", 1420, 300, 6000))


def wheel_helper_current():
    try:
        return MOUSE_HELPER.read_bytes() == (SOURCE / "wheel-settings.py").read_bytes()
    except OSError:
        return False


def dropin_contents():
    path = str(LIBRARY)
    if any(character in path for character in '\n\r"\\%:\t '):
        raise ValueError("The local data path contains an unsupported character.")
    return f'# Managed by Mos for Ubuntu\n[Service]\nEnvironment="LD_PRELOAD={path}"\n'


def configure_session(enabled):
    expected = dropin_contents()
    if DROPIN.is_symlink() or (DROPIN.exists() and DROPIN.read_text() != expected):
        raise ValueError("The GNOME service drop-in differs from the app’s version.")
    if enabled:
        if not LIBRARY.is_file():
            raise ValueError("Run install-backends.sh to build the touchpad filter.")
        if os.environ.get("XDG_SESSION_TYPE") != "wayland" or "gnome" not in os.environ.get("XDG_CURRENT_DESKTOP", "").lower().split(":"):
            raise ValueError("Touchpad filtering requires a GNOME Wayland session.")
        other = CONFIG / "environment.d/wayland-scroll-factor.conf"
        if other.exists() and any(line.lstrip().startswith("LD_PRELOAD=") for line in other.read_text().splitlines()):
            raise ValueError("Disable Wayland Scroll Factor before enabling this touchpad filter.")
        atomic_text(DROPIN, expected)
    else:
        DROPIN.unlink(missing_ok=True)


def command(*args, check=True, timeout=15):
    return subprocess.run(args, text=True, capture_output=True, check=check, timeout=timeout)


def backend_status():
    service = command("/usr/bin/systemctl", "show", WHEEL_SERVICE,
                      "--property=ActiveState", "--property=MainPID", check=False)
    state = dict(line.split("=", 1) for line in service.stdout.splitlines() if "=" in line)
    if state.get("ActiveState") != "active":
        return {"inactive": "Off", "failed": "Service failed", "activating": "Starting…"}.get(
            state.get("ActiveState"), "Service status unavailable")
    pid = state.get("MainPID", "")
    if pid.isdecimal() and pid != "0":
        log = command("/usr/bin/journalctl", "-q", "-b", "-n", "1", "--no-pager", "-o", "cat",
                      "-u", WHEEL_SERVICE, "-g", "Input device: |Waiting for a compatible mouse",
                      f"_PID={pid}", check=False).stdout.strip()
        if "Waiting for a compatible mouse" in log:
            return "Running. Waiting for a compatible mouse."
        device = re.search(r"Input device: (.+) \(/dev/input/(event[0-9]+)\)", log)
        if device:
            name, event = device.groups()
            try:
                attached = Path(f"/sys/class/input/{event}/device/name").read_text().strip()
                if attached == name:
                    return f"Running for {name}"
            except OSError:
                pass
    return "Service running"


def scale_row(title, subtitle, initial, low, high, step, suffix="", digits=0, format_value=None):
    row = Adw.ActionRow(title=title, subtitle=subtitle)
    scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, low, high, step)
    scale.set_value(initial)
    scale.set_digits(digits)
    scale.set_draw_value(True)
    scale.set_value_pos(Gtk.PositionType.RIGHT)
    if format_value is None:
        format_value = lambda value: f"{value:.{digits}f}{suffix}"
    scale.set_format_value_func(lambda _, current: format_value(current))
    scale.set_size_request(155, -1)
    scale.set_valign(Gtk.Align.CENTER)
    scale.update_property([Gtk.AccessibleProperty.LABEL], [title])
    row.add_suffix(scale)
    row.set_activatable_widget(scale)
    return row, scale


def action_row(title, subtitle, label, callback, suggested=False):
    row = Adw.ActionRow(title=title, subtitle=subtitle)
    button = Gtk.Button(label=label, valign=Gtk.Align.CENTER)
    if suggested:
        button.add_css_class("suggested-action")
    button.connect("clicked", callback)
    row.add_suffix(button)
    row.set_activatable_widget(button)
    return row, button


class Window(Adw.ApplicationWindow):
    __gtype_name__ = "MosForUbuntuWindow"

    def __init__(self, application):
        super().__init__(application=application, title="Mos", default_width=560, default_height=710)
        self.touchpad_enabled, vertical, horizontal, smoothing = read_touchpad()
        self.wheel_busy = False
        self.wheel_status_request = 0
        self.touch_busy = False
        self.runtime_filter = "unknown"
        self.overlay = Adw.ToastOverlay()
        view = Adw.ToolbarView()
        view.add_top_bar(Adw.HeaderBar())
        view.set_content(self.overlay)
        self.set_content(view)
        page = Adw.PreferencesPage()
        self.overlay.set_child(page)

        if not (LIBRARY.is_file() and MOUSE_HELPER.is_file() and MOUSE_CONFIG.is_file()):
            setup = Adw.PreferencesGroup(title="First-time setup")
            setup_row, _ = action_row(
                "Install scrolling support", "Opens a terminal for administrator approval",
                "Open setup", self.open_setup,
            )
            setup.add(setup_row)
            page.add(setup)

        touch = Adw.PreferencesGroup(title="Touchpad", description="Apply two-finger scrolling settings across the GNOME session.")
        page.add(touch)
        self.touch_status, self.touch_button = action_row("Global touchpad filter", "", "Enable", self.toggle_touchpad)
        touch.add(self.touch_status)
        row, self.vertical = scale_row("Vertical distance", "Distance per two-finger swipe", vertical, 1, 150, 1, "%")
        touch.add(row)
        row, self.horizontal = scale_row("Horizontal distance", "Distance per two-finger swipe", horizontal, 20, 150, 1, "%")
        touch.add(row)
        row, self.smoothing = scale_row("Smoothing", "Soften changes during a swipe", smoothing, 0, 65, 1, "%")
        touch.add(row)
        for scale in (self.vertical, self.horizontal, self.smoothing):
            scale.connect("value-changed", self.save_touchpad)
        reset, _ = action_row("Touchpad defaults", "Restore regular scroll distance and motion", "Reset", self.reset_touch)
        touch.add(reset)

        wheel = Adw.PreferencesGroup(title="Mouse wheel", description="Add a smooth glide to a physical mouse wheel.")
        page.add(wheel)
        self.wheel_status = Adw.ActionRow(title="Wheel service")
        self.wheel_update = Gtk.Button(label="Update helper", valign=Gtk.Align.CENTER)
        self.wheel_update.connect("clicked", lambda *_: self.open_setup(wheel_only=True))
        self.wheel_status.add_suffix(self.wheel_update)
        wheel.add(self.wheel_status)
        distance, braking = read_wheel()
        row, self.distance = scale_row(
            "Distance per notch", "100% is one standard wheel step", distance, 40, 240, 1,
            format_value=lambda units: f"{units / 1.2:.1f}%",
        )
        wheel.add(row)
        row, self.braking = scale_row("Glide braking", "Lower values give the wheel a longer glide", braking, 300, 6000, 10)
        wheel.add(row)
        row = Adw.ActionRow(title="Mouse smoothing")
        controls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6, valign=Gtk.Align.CENTER)
        self.wheel_off = Gtk.Button(label="Turn off")
        self.wheel_apply = Gtk.Button(label="Apply and enable")
        self.wheel_apply.add_css_class("suggested-action")
        self.wheel_off.connect("clicked", lambda *_: self.change_wheel(False))
        self.wheel_apply.connect("clicked", lambda *_: self.change_wheel(True))
        controls.append(self.wheel_off)
        controls.append(self.wheel_apply)
        row.add_suffix(controls)
        wheel.add(row)

        directions = Adw.PreferencesGroup(title="Scroll direction")
        page.add(directions)
        self.direction_settings = []
        for device, title in (("touchpad", "Natural scrolling for touchpad"), ("mouse", "Natural scrolling for mouse")):
            settings = Gio.Settings.new("org.gnome.desktop.peripherals." + device)
            row = Adw.SwitchRow(title=title)
            settings.bind("natural-scroll", row, "active", Gio.SettingsBindFlags.DEFAULT)
            self.direction_settings.append(settings)
            directions.add(row)
        self.refresh_touchpad()
        self.run_async(loaded_touchpad_filter, self.filter_status_done)
        self.refresh_wheel()

    def open_setup(self, *_, wheel_only=False):
        try:
            arguments = ["--wheel-helper-only"] if wheel_only else []
            subprocess.Popen([
                "/usr/bin/xdg-terminal-exec", "--", "/usr/bin/bash", "-c",
                'bash "$@"; status=$?; '
                'if ((status == 0)); then printf "\nReopen Mos.\n"; fi; '
                'read -r -p "Press Enter to close this window. " _; exit "$status"',
                "mos-for-ubuntu-setup", str(SOURCE / "install-backends.sh"), *arguments,
            ])
        except OSError as error:
            self.message(str(error))

    def message(self, text):
        self.overlay.add_toast(Adw.Toast(title=text, timeout=6))

    def touchpad_values(self):
        return tuple(round(scale.get_value()) for scale in (self.vertical, self.horizontal, self.smoothing))

    def save_touchpad(self, *_):
        try:
            atomic_text(TOUCHPAD, touchpad_text(self.touchpad_enabled, *self.touchpad_values()))
        except (OSError, ValueError) as error:
            self.message(str(error))
        self.refresh_touchpad()

    def reset_touch(self, *_):
        for scale, value in ((self.vertical, 100), (self.horizontal, 100), (self.smoothing, 0)):
            scale.set_value(value)
        self.save_touchpad()

    def refresh_touchpad(self):
        ready = LIBRARY.is_file()
        self.touch_button.set_label("Disable" if self.touchpad_enabled else "Enable")
        self.touch_button.set_sensitive((ready or self.touchpad_enabled) and not self.touch_busy)
        if not self.touchpad_enabled:
            status = "Disabled" if ready else "Run install-backends.sh to build the filter."
        elif self.runtime_filter == "current":
            status = "Filter loaded. Changes apply while scrolling."
        elif self.runtime_filter == "stale":
            if self.vertical.get_value() < 20:
                status = "Using 20% until you log out and back in to load the update."
            else:
                status = "An older filter is running. Log out and back in to update it."
        elif self.runtime_filter == "absent":
            status = "Filter configured. Log out and back in to load it."
        else:
            status = "Filter configured. The running version could not be verified."
        self.touch_status.set_subtitle(status)

    def filter_status_done(self, result, error):
        self.runtime_filter = result or "unknown"
        self.refresh_touchpad()

    def toggle_touchpad(self, *_):
        next_state = not self.touchpad_enabled
        try:
            previous_dropin = DROPIN.exists()
            configure_session(next_state)
            try:
                atomic_text(TOUCHPAD, touchpad_text(next_state, *self.touchpad_values()))
            except (OSError, ValueError):
                configure_session(previous_dropin)
                raise
        except (OSError, ValueError) as error:
            self.message(str(error))
            return
        self.touchpad_enabled = next_state
        self.touch_busy = True
        self.refresh_touchpad()
        self.run_async(lambda: command("/usr/bin/systemctl", "--user", "daemon-reload"), self.touch_done)

    def touch_done(self, completed, error):
        self.touch_busy = False
        self.refresh_touchpad()
        self.message(error or "Log out and back in to reload the GNOME input filter.")

    def refresh_wheel(self):
        self.wheel_status_request += 1
        self.wheel_off.set_sensitive(MOUSE_HELPER.is_file() and not self.wheel_busy)
        current = wheel_helper_current()
        self.wheel_apply.set_sensitive(current and MOUSE_CONFIG.is_file() and not self.wheel_busy)
        self.wheel_update.set_visible(MOUSE_CONFIG.is_file() and not current)
        self.wheel_update.set_sensitive(not self.wheel_busy)
        if self.wheel_busy:
            return
        if not MOUSE_CONFIG.is_file():
            self.wheel_status.set_subtitle("Run setup to install Smooth Scroll Linux.")
        elif not current:
            self.wheel_status.set_subtitle("Update the installed wheel helper to apply settings.")
        else:
            request = self.wheel_status_request
            self.wheel_status.set_subtitle("Checking…")
            self.run_async(backend_status, lambda result, error: self.wheel_status_done(request, result, error))

    def wheel_status_done(self, request, result, error):
        if request == self.wheel_status_request:
            self.wheel_status.set_subtitle(result or "Service status unavailable")

    def change_wheel(self, enabled):
        if enabled and not wheel_helper_current():
            self.refresh_wheel()
            self.message("Update the installed wheel helper before applying settings.")
            return
        args = ["apply", str(round(self.distance.get_value())), str(round(self.braking.get_value()))] if enabled else ["off"]
        self.wheel_busy = True
        self.wheel_status.set_subtitle("Waiting for administrator approval…")
        self.refresh_wheel()
        self.run_async(
            lambda: command("/usr/bin/pkexec", str(MOUSE_HELPER), *args, timeout=None),
            lambda completed, error: self.wheel_done(enabled, completed, error),
        )

    def wheel_done(self, enabled, completed, error):
        self.wheel_busy = False
        self.refresh_wheel()
        if error:
            dialog = Adw.AlertDialog(heading="Mouse wheel settings could not be applied",
                                     body=error)
            dialog.add_response("close", "Close")
            dialog.present(self)
        else:
            self.message("Mouse wheel settings applied." if enabled else "Mouse smoothing turned off.")

    @staticmethod
    def run_async(operation, callback):
        def task():
            try:
                result, error = operation(), None
            except subprocess.CalledProcessError as exc:
                result = None
                error = (exc.stderr or "").strip() or "The operation did not complete."
            except (OSError, subprocess.TimeoutExpired) as exc:
                result, error = None, str(exc)
            GLib.idle_add(callback, result, error)
        threading.Thread(target=task, daemon=True).start()


class App(Adw.Application):
    __gtype_name__ = "MosForUbuntuApplication"

    def do_activate(self):
        window = self.get_active_window() or Window(self)
        window.present()


if __name__ == "__main__":
    if not Gtk.init_check():
        raise SystemExit("Open Mos from your GNOME desktop session.")
    raise SystemExit(App(application_id=APP_ID).run())
