"""Regression tests for the mouse smoothing settings and service transaction."""

import importlib.util
import os
from pathlib import Path
import tempfile
import tomllib
from types import SimpleNamespace
import unittest
from unittest import mock

SOURCE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("mos_wheel", SOURCE / "wheel-settings.py")
wheel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wheel)

ORIGINAL = """# Example config
device_filter_mode = 0
device_filter_rules = [
    { name = "A mouse I excluded" },
]
wheel_tick_distance = 120  # travel
min_deceleration = 1420
max_deceleration = 3500
unrelated_setting = "keep me"

[[profiles]]
wheel_passthrough = true
wheel_tick_distance = 80
"""


class FakeService:
    def __init__(self, active="inactive", enabled="disabled"):
        self.status = {
            "ActiveState": active, "UnitFileState": enabled, "MainPID": "101" if active == "active" else "0",
            "NRestarts": "0",
        }
        self.fail = None
        self.restarts = 0

    def run(self, *args):
        action = args[0]
        if action == self.fail:
            self.fail = None
            raise RuntimeError(f"Simulated {action} failure")
        if action == "show":
            return "\n".join(f"{key}={value}" for key, value in self.status.items())
        if action == "restart":
            self.restarts += 1
            self.status.update(ActiveState="active", MainPID=str(101 + self.restarts))
        elif action == "stop":
            self.status.update(ActiveState="inactive", MainPID="0")
        elif action == "enable":
            self.status["UnitFileState"] = "enabled-runtime" if "--runtime" in args else "enabled"
        elif action == "disable":
            if self.status["UnitFileState"] != "enabled-runtime" or "--runtime" in args:
                self.status["UnitFileState"] = "disabled"
        else:
            raise AssertionError(args)


class WheelSettingsTest(unittest.TestCase):
    def test_apply_dispatch_uses_braking(self):
        with tempfile.TemporaryDirectory() as directory:
            metadata = SimpleNamespace(st_mode=0o100600, st_uid=0)
            with mock.patch.object(wheel, "LOCK", str(Path(directory) / "lock")), \
                    mock.patch.object(wheel.os, "geteuid", return_value=0), \
                    mock.patch.object(wheel.os, "fstat", return_value=metadata), \
                    mock.patch.object(wheel, "apply") as apply, \
                    mock.patch.object(wheel, "turn_off") as off:
                wheel.main(["apply", "120", "1420"])
                apply.assert_called_once_with(120, 1420)
                wheel.main(["off"])
                off.assert_called_once_with()
                for arguments in (["apply", "39", "1420"], ["apply", "120", "6001"], ["apply", "a", "b"]):
                    with self.assertRaises(ValueError):
                        wheel.main(arguments)

    def test_preserve_other_profiles_and_exclude_internal_devices(self):
        new = wheel.updated_config(ORIGINAL, 40, 6000)
        old_data, data = tomllib.loads(ORIGINAL), tomllib.loads(new)
        self.assertEqual(data["profiles"], old_data["profiles"])
        self.assertEqual(data["unrelated_setting"], "keep me")
        self.assertEqual(data["min_deceleration"], 6000)
        self.assertEqual(data["max_deceleration"], 6000)
        self.assertEqual(data["wheel_tick_distance"], 40)
        self.assertIn("# travel", new)
        self.assertEqual(data["device_filter_rules"], [
            *({"name": name} for name in wheel.INTERNAL_POINTERS), *old_data["device_filter_rules"],
        ])
        self.assertEqual(wheel.updated_config(new, 40, 6000), new)

    def test_allowlist_compatible_with_builtin_exclusions(self):
        external_only = 'device_filter_mode = 1\ndevice_filter_rules = [{ vendor_id = 0x046d, product_id = 0x40bb }]\n'
        self.assertEqual(wheel.exclude_internal_devices(external_only), external_only)
        with self.assertRaisesRegex(ValueError, "built-in"):
            wheel.exclude_internal_devices(external_only.replace("0x046d", "0x27c6").replace("0x40bb", "0x0f97"))

    def test_config_write_preserves_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "smooth-scroll.toml"
            config.write_text(ORIGINAL)
            config.chmod(0o640)
            metadata = config.stat()
            wheel.write_config(config, "wheel_tick_distance = 42\n", metadata)
            self.assertEqual(config.read_text(), "wheel_tick_distance = 42\n")
            self.assertEqual(config.stat().st_mode & 0o777, 0o640)
            self.assertEqual(config.stat().st_gid, os.getgid())

    def test_service_apply_and_off(self):
        service = FakeService()
        config = mock.Mock()
        config.lstat.return_value = SimpleNamespace(st_mode=0o100644, st_uid=0)
        config.read_bytes.return_value = ORIGINAL.encode()
        with mock.patch.object(wheel, "CONFIG", config), \
                mock.patch.object(wheel, "systemctl", side_effect=service.run), \
                mock.patch.object(wheel, "write_config") as save, \
                mock.patch.object(wheel.time, "sleep"):
            wheel.apply(110, 1250)
            self.assertEqual(service.status["UnitFileState"], "enabled")
            self.assertEqual(service.status["ActiveState"], "active")
            self.assertEqual(tomllib.loads(save.call_args.args[1])["min_deceleration"], 1250)
            wheel.turn_off()
            self.assertEqual(service.status["ActiveState"], "inactive")
            self.assertEqual(service.status["UnitFileState"], "disabled")

    def test_failed_apply_rolls_back_config_and_service(self):
        for active, enabled, failure in (
            ("inactive", "disabled", "enable"),
            ("active", "enabled", "restart"),
        ):
            with self.subTest(active=active, failure=failure):
                service = FakeService(active, enabled)
                service.fail = failure
                config = mock.Mock()
                config.lstat.return_value = SimpleNamespace(st_mode=0o100644, st_uid=0)
                config.read_bytes.return_value = ORIGINAL.encode()
                with mock.patch.object(wheel, "CONFIG", config), \
                        mock.patch.object(wheel, "systemctl", side_effect=service.run), \
                        mock.patch.object(wheel, "write_config") as save, \
                        mock.patch.object(wheel.time, "sleep"):
                    with self.assertRaisesRegex(RuntimeError, "Previous wheel settings restored"):
                        wheel.apply(90, 900)
                    self.assertEqual(save.call_args.args[1], ORIGINAL)
                    self.assertEqual(service.status["ActiveState"], active)
                    self.assertEqual(service.status["UnitFileState"], enabled)

    def test_auto_restart_is_not_a_successful_start(self):
        first = {"ActiveState": "active", "MainPID": "100", "NRestarts": "0"}
        later = {"ActiveState": "active", "MainPID": "101", "NRestarts": "1"}
        with mock.patch.object(wheel, "service_state", side_effect=[first, later]), \
                mock.patch.object(wheel.time, "sleep"):
            with self.assertRaisesRegex(RuntimeError, "did not stay running"):
                wheel.check_started()


if __name__ == "__main__":
    unittest.main()
