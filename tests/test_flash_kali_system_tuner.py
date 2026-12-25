#!/usr/bin/env python3
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

MODULE_PATH = Path(__file__).resolve().parents[1] / "flash-kali-system-tuner.py"
SPEC = importlib.util.spec_from_file_location("flash_kali_system_tuner", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class DwmDetectionTests(unittest.TestCase):
    def test_detects_suckless_dwm_only(self):
        self.assertTrue(MODULE.detect_dwm("dwm"))
        self.assertFalse(MODULE.detect_dwm("xfwm4"))
        self.assertFalse(MODULE.detect_dwm("i3"))

    def test_detects_dwm_process_fallback(self):
        with patch.object(MODULE, "detect_window_manager", return_value="dwm"):
            self.assertTrue(MODULE.detect_dwm())


class PicomProfileTests(unittest.TestCase):
    def test_generated_profile_uses_vsync_and_subtle_oled_shadows(self):
        config = MODULE.build_picom_config("glx")
        self.assertIn('backend = "glx";', config)
        self.assertIn("vsync = true;", config)
        self.assertIn("shadow = true;", config)
        self.assertIn("shadow-radius = 8;", config)
        self.assertIn("shadow-opacity = 0.28;", config)
        self.assertIn("fading = false;", config)
        self.assertIn("use-damage = true;", config)
        self.assertIn("unredir-if-possible = false;", config)

    def test_upgrade_recognizes_exact_previous_flash_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "picom-dwm.conf"
            target.write_text(MODULE.build_previous_picom_config("xrender"))
            result = MODULE.write_dwm_profile(target, "glx")
            self.assertEqual(result, "upgraded-legacy-flash-profile")
            self.assertEqual(target.read_text(), MODULE.build_picom_config("glx"))

    def test_upgrades_only_an_exact_legacy_flash_profile_to_vsync_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "picom-dwm.conf"
            target.write_text(MODULE.build_legacy_picom_config("xrender"))
            result = MODULE.write_dwm_profile(target, "glx")
            self.assertEqual(result, "upgraded-legacy-flash-profile")
            self.assertEqual(target.read_text(), MODULE.build_picom_config("glx"))
            self.assertIn("vsync = true;", target.read_text())

    def test_restore_removes_legacy_flash_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "picom-dwm.conf"
            target.write_text(MODULE.build_legacy_picom_config("xrender"))
            self.assertTrue(MODULE.remove_dwm_profile(target))
            self.assertFalse(target.exists())

    def test_picom_profile_symlinks_are_never_followed_or_replaced(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "picom-dwm.conf"
            original = Path(temp) / "user-picom.conf"
            original.write_text("custom user profile\n")
            target.symlink_to(original)
            with self.assertRaises(FileExistsError):
                MODULE.write_dwm_profile(target, "glx")
            self.assertEqual(original.read_text(), "custom user profile\n")

    def test_rejects_unknown_backend(self):
        with self.assertRaises(ValueError):
            MODULE.build_picom_config("invalid")

    def test_profile_is_created_without_touching_user_file(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "picom-dwm.conf"
            self.assertEqual(MODULE.write_dwm_profile(target, "xrender"), "created")
            self.assertEqual(target.read_text(), MODULE.build_picom_config("xrender"))
            self.assertEqual(MODULE.write_dwm_profile(target, "xrender"), "already-current")

    def test_existing_custom_profile_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "picom-dwm.conf"
            target.write_text("user settings\n")
            with self.assertRaises(FileExistsError):
                MODULE.write_dwm_profile(target, "glx")
            self.assertEqual(target.read_text(), "user settings\n")

    def test_restore_removes_only_unmodified_flash_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "picom-dwm.conf"
            target.write_text(MODULE.build_picom_config("glx"))
            self.assertTrue(MODULE.remove_dwm_profile(target))
            self.assertFalse(target.exists())

    def test_restore_preserves_user_modified_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "picom-dwm.conf"
            target.write_text(MODULE.build_picom_config("glx") + "# user edit\n")
            self.assertFalse(MODULE.remove_dwm_profile(target))
            self.assertTrue(target.exists())


class CompositorSafetyTests(unittest.TestCase):
    def test_does_not_replace_an_existing_compositor(self):
        with patch.object(MODULE.os, "environ", {"DISPLAY": ":0"}), \
             patch.object(MODULE.shutil, "which", return_value="/usr/bin/picom"), \
             patch.object(MODULE, "detect_compositors", return_value=["compton"]):
            self.assertIn("Existing compositor", MODULE.start_picom(Path("/unused")))

    def test_auto_backend_falls_back_to_xrender_without_glxinfo(self):
        with patch.object(MODULE.shutil, "which", return_value=None):
            self.assertEqual(MODULE.choose_picom_backend("auto"), "xrender")

    def test_explicit_backend_is_respected(self):
        self.assertEqual(MODULE.choose_picom_backend("glx"), "glx")
        self.assertEqual(MODULE.choose_picom_backend("xrender"), "xrender")

    def test_auto_backend_requires_opengl_33_and_direct_rendering(self):
        from types import SimpleNamespace
        output = "direct rendering: Yes\nOpenGL version string: 3.2 Mesa 22.0\n"
        with patch.object(MODULE.shutil, "which", return_value="/usr/bin/glxinfo"), \
             patch.object(MODULE.os, "environ", {"DISPLAY": ":0"}), \
             patch.object(MODULE, "run", return_value=SimpleNamespace(returncode=0, stdout=output)):
            self.assertEqual(MODULE.choose_picom_backend("auto"), "xrender")

    def test_auto_backend_selects_glx_with_direct_opengl_33_or_newer(self):
        from types import SimpleNamespace
        output = "direct rendering: Yes\nOpenGL version string: 4.6 Mesa 24.0\n"
        with patch.object(MODULE.shutil, "which", return_value="/usr/bin/glxinfo"), \
             patch.object(MODULE.os, "environ", {"DISPLAY": ":0"}), \
             patch.object(MODULE, "run", return_value=SimpleNamespace(returncode=0, stdout=output)):
            self.assertEqual(MODULE.choose_picom_backend("auto"), "glx")



class DwmSessionServiceTests(unittest.TestCase):
    def test_imports_display_environment_from_current_users_dwm_process(self):
        import tempfile
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as temp:
            proc = Path(temp) / "4321"
            proc.mkdir()
            (proc / "status").write_text("Name:\tdwm\nUid:\t1000\t1000\t1000\t1000\n")
            (proc / "environ").write_bytes(
                b"DISPLAY=:77\0XAUTHORITY=/tmp/dwm-auth\0XDG_RUNTIME_DIR=/run/user/1000\0"
            )
            with patch.dict(MODULE.os.environ, {}, clear=True), \
                 patch.object(MODULE.os, "geteuid", return_value=1000), \
                 patch.object(MODULE.shutil, "which", return_value="/usr/bin/pgrep"), \
                 patch.object(MODULE, "run", return_value=SimpleNamespace(returncode=0, stdout="4321\n")):
                self.assertTrue(MODULE.import_dwm_session_environment(Path(temp)))
                self.assertEqual(MODULE.os.environ.get("DISPLAY"), ":77")
                self.assertEqual(MODULE.os.environ.get("XAUTHORITY"), "/tmp/dwm-auth")

    def test_dwm_service_creates_flash_profile_and_starts_only_through_safe_gate(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as temp:
            config = Path(temp) / "picom-dwm.conf"
            env = {"DISPLAY": ":1"}
            with patch.dict(MODULE.os.environ, env, clear=True), \
                 patch.object(MODULE, "detect_window_manager", return_value="dwm"), \
                 patch.object(MODULE, "import_dwm_session_environment", return_value=True), \
                 patch.object(MODULE, "choose_picom_backend", return_value="xrender"), \
                 patch.object(MODULE, "start_picom", return_value="started") as start:
                result = MODULE.manage_dwm_session(config)
            self.assertIn("started", result)
            self.assertEqual(config.read_text(), MODULE.build_picom_config("xrender"))
            start.assert_called_once_with(config)

    def test_dwm_service_never_starts_picom_with_a_user_modified_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            config = Path(temp) / "picom-dwm.conf"
            config.write_text("user-owned Picom settings\n")
            with patch.dict(MODULE.os.environ, {"DISPLAY": ":1"}), \
                 patch.object(MODULE, "detect_window_manager", return_value="dwm"), \
                 patch.object(MODULE, "import_dwm_session_environment", return_value=True), \
                 patch.object(MODULE, "choose_picom_backend", return_value="xrender"), \
                 patch.object(MODULE, "start_picom") as start:
                result = MODULE.manage_dwm_session(config)
            self.assertIn("preserved", result.lower())
            start.assert_not_called()
            self.assertEqual(config.read_text(), "user-owned Picom settings\n")

    def test_dwm_service_stops_only_flash_picom_when_dwm_is_not_active(self):
        with tempfile.TemporaryDirectory() as temp:
            state = Path(temp) / "picom.pid.json"
            state.write_text('{"pid":123,"config":"/tmp/picom-dwm.conf"}')
            with patch.object(MODULE, "PID_STATE", state), \
                 patch.object(MODULE, "detect_window_manager", return_value="xfwm4"), \
                 patch.object(MODULE, "stop_our_picom", return_value="stopped FLASH Picom") as stop:
                result = MODULE.manage_dwm_session()
            self.assertIn("stopped FLASH Picom", result)
            stop.assert_called_once()



    def test_service_stops_its_picom_when_a_different_compositor_appears(self):
        with tempfile.TemporaryDirectory() as temp:
            state = Path(temp) / "picom.pid.json"
            state.write_text('{"pid":123,"config":"/tmp/picom-dwm.conf"}')
            with patch.dict(MODULE.os.environ, {"DISPLAY": ":1"}), \
                 patch.object(MODULE, "PID_STATE", state), \
                 patch.object(MODULE, "detect_window_manager", return_value="dwm"), \
                 patch.object(MODULE, "import_dwm_session_environment", return_value=True), \
                 patch.object(MODULE, "detect_compositors", return_value=["picom", "compton"]), \
                 patch.object(MODULE, "stop_our_picom", return_value="stopped FLASH Picom") as stop:
                result = MODULE.manage_dwm_session()
            self.assertIn("External compositor detected", result)
            stop.assert_called_once()

    def test_daemon_rejects_root_and_normalizes_poll_interval(self):
        self.assertEqual(MODULE.normalize_daemon_interval(1), 5)
        self.assertEqual(MODULE.normalize_daemon_interval(999), 60)
        self.assertEqual(MODULE.normalize_daemon_interval(15), 15)




class NativeHardwareDiscoveryTests(unittest.TestCase):
    def write(self, root, relative, value):
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(value, encoding="utf-8")
        return target

    def test_network_eee_parser_accepts_active_status_suffix(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            interface = root / "class/net/eth0"
            interface.mkdir(parents=True)
            (interface / "type").write_text("1", encoding="utf-8")
            (interface / "operstate").write_text("up", encoding="utf-8")
            result = type("Result", (), {
                "returncode": 0,
                "stdout": "EEE settings for eth0:\n\tEEE status: enabled - active\n",
                "stderr": "",
            })()
            with patch.object(MODULE.shutil, "which", return_value="/usr/sbin/ethtool"), \
                 patch.object(MODULE, "run", return_value=result):
                found = MODULE.discover_network_eee(root)
        self.assertEqual(found, [{
            "interface": "eth0",
            "supported": True,
            "enabled": True,
            "reason": "kernel ethtool EEE interface",
        }])

    def test_parse_bracketed_sysfs_policy(self):
        current, available = MODULE.parse_bracketed_choice(
            "[default] performance powersave powersupersave"
        )
        self.assertEqual(current, "default")
        self.assertEqual(available, ["default", "performance", "powersave", "powersupersave"])

    def test_detects_hid_usb_peripheral_but_excludes_hub_and_storage(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.write(root, "bus/usb/devices/1-2/power/control", "auto\n")
            self.write(root, "bus/usb/devices/1-2/bDeviceClass", "00\n")
            self.write(root, "bus/usb/devices/1-2/manufacturer", "Example\n")
            self.write(root, "bus/usb/devices/1-2/product", "Gaming Keyboard\n")
            self.write(root, "bus/usb/devices/1-2:1.0/bInterfaceClass", "03\n")
            self.write(root, "bus/usb/devices/1-3/power/control", "auto\n")
            self.write(root, "bus/usb/devices/1-3/bDeviceClass", "08\n")
            self.write(root, "bus/usb/devices/1-4/power/control", "auto\n")
            self.write(root, "bus/usb/devices/1-4/bDeviceClass", "09\n")
            found = MODULE.discover_usb_low_latency_devices(root)
        self.assertEqual([item["name"] for item in found], ["1-2"])
        self.assertIn("HID", found[0]["roles"])
        self.assertEqual(found[0]["current"], "auto")

    def test_discovers_bound_gpu_network_audio_and_usb_controller_runtime_pm(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cases = {
                "0000:01:00.0": "0x030000",
                "0000:02:00.0": "0x020000",
                "0000:03:00.0": "0x040300",
                "0000:04:00.0": "0x0c0300",
                "0000:05:00.0": "0x060000",
            }
            for address, class_code in cases.items():
                self.write(root, f"bus/pci/devices/{address}/class", class_code)
                self.write(root, f"bus/pci/devices/{address}/vendor", "0x1234")
                self.write(root, f"bus/pci/devices/{address}/device", "0xabcd")
                self.write(root, f"bus/pci/devices/{address}/power/control", "auto")
                driver_dir = root / "drivers" / "test-driver"
                driver_dir.mkdir(parents=True, exist_ok=True)
                (root / f"bus/pci/devices/{address}/driver").symlink_to(driver_dir)
            found = MODULE.discover_pci_runtime_pm_devices(root)
        self.assertEqual(len(found), 4)
        self.assertEqual({item["role"] for item in found}, {"GPU", "network", "audio", "USB-controller"})

    def test_builds_gaming_plan_only_for_kernel_exposed_low_latency_controls(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.write(root, "module/pcie_aspm/parameters/policy", "[default] performance powersave\n")
            self.write(root, "bus/usb/devices/1-2/power/control", "auto\n")
            self.write(root, "bus/usb/devices/1-2/bDeviceClass", "03\n")
            self.write(root, "bus/pci/devices/0000:01:00.0/class", "0x030000")
            self.write(root, "bus/pci/devices/0000:01:00.0/power/control", "auto\n")
            (root / "bus/pci/devices/0000:01:00.0/driver").symlink_to(root / "drivers/nvidia")
            (root / "drivers/nvidia").mkdir(parents=True, exist_ok=True)
            self.write(root, "class/scsi_host/host0/link_power_management_policy", "med_power_with_dipm\n")
            self.write(root, "class/scsi_host/host0/available_link_power_management_policy", "min_power medium_power med_power_with_dipm max_performance\n")
            with patch.object(MODULE, "discover_network_eee", return_value=[]), \
                 patch.object(MODULE, "active_external_power_managers", return_value=[]):
                plan = MODULE.build_kali_hardware_plan("gaming", root)
        keys = {item["key"] for item in plan["targets"]}
        self.assertEqual(keys, {"pcie-aspm", "usb:1-2", "pci:0000:01:00.0", "sata:host0"})
        self.assertTrue(plan["can_apply"])
        self.assertTrue(plan["read_only"])

    def test_apply_and_restore_are_root_owned_and_conflict_aware(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "sys"
            root.mkdir()
            state = Path(temporary) / "state.json"
            self.write(root, "module/pcie_aspm/parameters/policy", "[default] performance powersave\n")
            self.write(root, "bus/usb/devices/1-2/power/control", "auto\n")
            self.write(root, "bus/usb/devices/1-2/bDeviceClass", "03\n")
            with patch.object(MODULE.os, "geteuid", return_value=0), \
                 patch.object(MODULE, "active_external_power_managers", return_value=[]), \
                 patch.object(MODULE, "discover_network_eee", return_value=[]):
                result = MODULE.apply_kali_hardware_profile("gaming", root, state)
            self.assertEqual(set(result["applied"]), {"pcie-aspm", "usb:1-2"})
            usb = root / "bus/usb/devices/1-2/power/control"
            self.assertEqual(usb.read_text().strip(), "on")
            with patch.object(MODULE.os, "geteuid", return_value=0):
                restored = MODULE.restore_kali_hardware_profile(root, state)
            self.assertEqual(set(restored["restored"]), {"pcie-aspm", "usb:1-2"})
            self.assertEqual(usb.read_text().strip(), "auto")
            self.assertFalse(state.exists())

    def test_hardware_restore_preserves_external_device_changes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "sys"
            root.mkdir()
            state = Path(temporary) / "state.json"
            control = self.write(root, "bus/usb/devices/1-2/power/control", "manual\n")
            state.write_text(
                MODULE.json.dumps({
                    "controls": {
                        "usb:1-2": {
                            "kind": "sysfs",
                            "path": str(control),
                            "original": "auto",
                            "applied": "on",
                            "device": "Keyboard",
                        }
                    }
                }),
                encoding="utf-8",
            )
            with patch.object(MODULE.os, "geteuid", return_value=0):
                result = MODULE.restore_kali_hardware_profile(root, state)
            self.assertEqual(len(result["conflicts"]), 1)
            self.assertEqual(control.read_text().strip(), "manual")
            self.assertTrue(state.exists())

    def test_apply_refuses_to_compete_with_tlp_or_power_profiles_daemon(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with patch.object(MODULE.os, "geteuid", return_value=0), \
                 patch.object(MODULE, "active_external_power_managers", return_value=["tlp.service"]):
                result = MODULE.apply_kali_hardware_profile("gaming", root, Path(temporary) / "state.json")
        self.assertIn("External power manager", result["error"])
        self.assertFalse((Path(temporary) / "state.json").exists())


class GameThreadAnalysisTests(unittest.TestCase):
    def write(self, path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value, encoding="utf-8")
        return path

    def test_thread_classifier_avoids_partial_word_role_matches(self):
        unknown = MODULE.classify_game_thread(201, 200, "DomainManager")
        self.assertEqual(unknown["role"], "unknown")
        self.assertEqual(unknown["recommendation"], "no automatic affinity change")

    def test_classifies_thread_roles_with_confidence_and_no_mutation(self):
        self.assertEqual(MODULE.classify_game_thread(200, 200, "RenderThread")["role"], "render")
        self.assertEqual(MODULE.classify_game_thread(201, 200, "AudioMixer")["role"], "audio")
        self.assertEqual(MODULE.classify_game_thread(202, 200, "NetworkWorker")["role"], "network")
        unknown = MODULE.classify_game_thread(203, 200, "TID203")
        self.assertEqual(unknown["role"], "unknown")
        self.assertEqual(unknown["recommendation"], "no automatic affinity change")

    def test_analyzes_owned_process_threads_read_only(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            process = root / "200"
            self.write(process / "status", "Name:\tgame\nUid:\t1000\t1000\t1000\t1000\n")
            self.write(process / "cmdline", "/usr/bin/game")
            for tid, name in ((200, "MainThread"), (201, "RenderThread"), (202, "AudioMixer")):
                task = process / "task" / str(tid)
                self.write(task / "comm", name)
                self.write(task / "stat", f"{tid} ({name}) " + " ".join(["S"] + ["0"] * 36))
                self.write(task / "wchan", "0")
                self.write(task / "schedstat", "1000 2000 3")
            with patch.object(MODULE.os, "geteuid", return_value=1000), \
                 patch.object(MODULE.os, "getuid", return_value=1000):
                result = MODULE.analyze_game_threads(200, root)
        self.assertEqual(result["thread_count"], 3)
        self.assertTrue(result["read_only"])
        self.assertTrue(result["heuristic_only"])
        self.assertEqual({item["role"] for item in result["threads"]}, {"main", "render", "audio"})
        self.assertEqual(result["threads"][0]["schedstat"]["runtime_ns"], 1000)

    def test_thread_analysis_rejects_foreign_process(self):
        with tempfile.TemporaryDirectory() as temporary:
            process = Path(temporary) / "200"
            self.write(process / "status", "Uid:\t2000\t2000\t2000\t2000\n")
            (process / "task").mkdir()
            with patch.object(MODULE.os, "geteuid", return_value=1000), \
                 patch.object(MODULE.os, "getuid", return_value=1000):
                with self.assertRaises(PermissionError):
                    MODULE.analyze_game_threads(200, Path(temporary))





    def test_restore_keeps_journal_when_a_managed_device_is_missing(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "sys"
            root.mkdir()
            state = Path(temporary) / "state.json"
            state.write_text(
                MODULE.json.dumps({
                    "controls": {
                        "usb:1-2": {
                            "kind": "sysfs",
                            "path": str(root / "bus/usb/devices/1-2/power/control"),
                            "original": "auto",
                            "applied": "on",
                            "device": "Keyboard",
                        }
                    }
                }),
                encoding="utf-8",
            )
            with patch.object(MODULE.os, "geteuid", return_value=0):
                result = MODULE.restore_kali_hardware_profile(root, state)
            self.assertEqual(result["missing"], ["usb:1-2"])
            self.assertTrue(state.exists())

    def test_apply_refuses_to_replace_corrupt_hardware_recovery_journal(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "sys"
            root.mkdir()
            state = Path(temporary) / "state.json"
            state.write_text("{ broken json", encoding="utf-8")
            with patch.object(MODULE.os, "geteuid", return_value=0), \
                 patch.object(MODULE, "active_external_power_managers", return_value=[]), \
                 patch.object(MODULE, "discover_network_eee", return_value=[]):
                result = MODULE.apply_kali_hardware_profile("gaming", root, state)
            self.assertIn("invalid recovery journal", result["error"].lower())
            self.assertEqual(state.read_text(encoding="utf-8"), "{ broken json")

    def test_restore_refuses_symlinked_hardware_recovery_journal(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "sys"
            root.mkdir()
            target = Path(temporary) / "external-state.json"
            target.write_text('{"controls":{}}', encoding="utf-8")
            state = Path(temporary) / "state.json"
            state.symlink_to(target)
            with patch.object(MODULE.os, "geteuid", return_value=0):
                result = MODULE.restore_kali_hardware_profile(root, state)
            self.assertTrue(result["conflicts"])
            self.assertTrue(state.is_symlink())
            self.assertTrue(target.exists())

    def test_game_inspect_cli_is_read_only_and_returns_json(self):
        from io import StringIO
        report = {"pid": 42, "thread_count": 1, "read_only": True}
        output = StringIO()
        with patch.object(MODULE, "analyze_game_threads", return_value=report), \
             patch("sys.stdout", output):
            result = MODULE.main(["game", "inspect", "--pid", "42"])
        self.assertEqual(result, 0)
        self.assertIn('"read_only": true', output.getvalue())

    def test_hardware_cli_plan_is_read_only_and_returns_json(self):
        from io import StringIO
        report = {"profile": "gaming", "targets": [], "read_only": True}
        output = StringIO()
        with patch.object(MODULE, "build_kali_hardware_plan", return_value=report), \
             patch("sys.stdout", output):
            result = MODULE.main(["hardware", "plan", "--profile", "gaming"])
        self.assertEqual(result, 0)
        self.assertIn('"read_only": true', output.getvalue())




class FullOsHardwareIntegrationTests(unittest.TestCase):
    def test_root_owned_os_hardware_command_uses_fixed_argument_vector(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as temp:
            binary = Path(temp) / "flash-os-hardware-tuner"
            binary.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            binary.chmod(0o755)
            with patch.object(MODULE, "OS_HARDWARE_TUNER", binary), \
                 patch.object(MODULE.shutil, "which", return_value=None), \
                 patch.object(MODULE, "run", return_value=SimpleNamespace(returncode=0, stdout='{"applied":[]}', stderr="")) as run:
                result = MODULE.run_os_hardware_tool(["apply", "--profile", "gaming"])
        self.assertEqual(result, 0)
        self.assertEqual(run.call_args.args[0], [str(binary), "apply", "--profile", "gaming"])

    def test_os_hardware_tool_failure_is_reported(self):
        with patch.object(MODULE.shutil, "which", return_value=None), \
             patch.object(MODULE, "OS_HARDWARE_TUNER", Path("/missing/flash-os-hardware-tuner")), \
             patch.object(Path, "home", return_value=Path("/nonexistent")):
            result = MODULE.run_os_hardware_tool(["restore"])
        self.assertEqual(result, 127)

    def test_unified_apply_delegates_storage_profile_after_device_power_profile(self):
        from types import SimpleNamespace
        args = SimpleNamespace(
            skip_cpu=True, backend="auto", start_picom=False,
            hardware_profile="gaming", enable_trim=False,
        )
        with patch.object(MODULE.os, "geteuid", return_value=1000), \
             patch.object(MODULE, "delegate_cpu_apply", return_value="CPU unchanged"), \
             patch.object(MODULE, "system_status", return_value={"window_manager": "xfwm4"}), \
             patch.object(MODULE, "request_hardware_apply", return_value="device hardware applied") as device, \
             patch.object(MODULE, "run_os_hardware_tool", return_value=0) as storage:
            result = MODULE.apply(args)
        self.assertEqual(result, 0)
        device.assert_called_once_with("gaming")
        storage.assert_called_once_with(["apply", "--profile", "gaming"])

    def test_hardware_restore_restores_device_and_block_io_subsystems(self):
        from types import SimpleNamespace
        args = SimpleNamespace(hardware=True, cpu=False)
        with patch.object(MODULE.os, "geteuid", return_value=1000), \
             patch.object(MODULE, "stop_our_picom", return_value="stopped"), \
             patch.object(MODULE, "remove_dwm_profile", return_value=True), \
             patch.object(MODULE, "restore_trim", return_value="trim restored"), \
             patch.object(MODULE, "_run_hardware_root_helper", return_value=0) as device, \
             patch.object(MODULE, "run_os_hardware_tool", return_value=0) as storage:
            result = MODULE.restore(args)
        self.assertEqual(result, 0)
        device.assert_called_once_with("restore")
        storage.assert_called_once_with(["restore"])


if __name__ == "__main__":
    unittest.main()
