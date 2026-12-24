#!/usr/bin/env python3
"""Regression tests for FLASH Windows Gaming Compatibility on Kali."""
from pathlib import Path
import importlib.util
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
APP_PATH = ROOT / "flash-windows-gaming-kali.py"
INSTALLER = ROOT / "install-flash-windows-gaming-kali.sh"
SPEC = importlib.util.spec_from_file_location("flash_windows_gaming_kali", APP_PATH)
app = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(app)


class InstallerContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = INSTALLER.read_text(encoding="utf-8")

    def test_installer_is_marked_and_targets_kali_debian_family(self):
        self.assertIn("# FLASH_WINDOWS_GAMING_KALI_INSTALLER_V1", self.source)
        self.assertIn("Kali Linux or a Debian-family derivative is required", self.source)

    def test_installer_runs_unprivileged_and_uses_sudo_only_for_apt_and_architecture(self):
        self.assertIn('$(id -u)" -ne 0', self.source)
        self.assertIn("sudo dpkg --add-architecture i386", self.source)
        self.assertIn("sudo env DEBIAN_FRONTEND=noninteractive apt-get install", self.source)
        self.assertNotIn("sudo bash", self.source)

    def test_installer_fetches_validated_application_from_linux_tools_main(self):
        self.assertIn("https://raw.githubusercontent.com/flashhez777/linux-tools/main", self.source)
        self.assertIn("flash-windows-gaming-kali.py", self.source)
        self.assertIn("python3 -m py_compile", self.source)

    def test_installer_installs_hid_sdl_vulkan_and_game_performance_packages(self):
        for package in ("steam-installer", "lutris", "steam-devices", "joystick", "evtest", "usbutils", "bluez",
                        "libhidapi-hidraw0", "libhidapi-libusb0", "libsdl2-2.0-0",
                        "libvulkan1", "vulkan-tools", "mesa-vulkan-drivers", "gamemode",
                        "mangohud", "gamescope", "wine32:i386"):
            self.assertIn(package, self.source)

    def test_uninstall_preserves_prefixes_and_system_packages_by_default(self):
        self.assertIn("--purge-prefix", self.source)
        self.assertIn('rm -rf -- "$STATE_DIR/prefixes"', self.source)
        self.assertIn("Wine prefixes and installed games were preserved", self.source)
        self.assertIn("Installed system packages and i386 architecture were left intact", self.source)


    def test_installer_adds_proton_and_multilib_graphics_audio_dependencies(self):
        for package in ("steam-installer", "protontricks", "wine32:i386", "libvulkan1:i386",
                        "mesa-vulkan-drivers:i386", "libgl1:i386", "libpulse0:i386",
                        "libfaudio0:i386", "libopenal1:i386", "libsdl2-2.0-0:i386",
                        "libx11-6:i386", "libwayland-client0:i386"):
            self.assertIn(package, self.source)

    def test_installer_registers_proton_default_windows_exe_handler(self):
        for marker in ("flash-windows-gaming-kali-exe", "application/x-ms-dos-executable",
                       "xdg-mime default", "open-exe", "steam://install/1493710",
                       "FLASH_WINDOWS_GAMING_KALI_EXE_MIME_V1"):
            self.assertIn(marker, self.source)

    def test_installer_restores_previous_exe_mime_defaults_on_uninstall(self):
        self.assertIn("restore_exe_mime_default", self.source)
        self.assertIn("previous-x-ms-dos-executable-mime-default.txt", self.source)
        self.assertIn("previous-x-msdownload-mime-default.txt", self.source)

    def test_installer_does_not_add_permissive_input_device_rules_or_kernel_modules(self):
        lowered = self.source.lower()
        self.assertNotIn("/etc/udev/rules.d", lowered)
        self.assertNotIn("modprobe", lowered)
        self.assertNotIn("chmod 666 /dev/input", lowered)
        self.assertNotIn("dkms", lowered)


class InputParsingTests(unittest.TestCase):
    SAMPLE = '''I: Bus=0003 Vendor=045e Product=0b13 Version=0111
N: Name="Xbox Wireless Controller"
H: Handlers=event7 js0

I: Bus=0003 Vendor=054c Product=0ce6 Version=0100
N: Name="Wireless Controller Touchpad"
H: Handlers=event9 js1

I: Bus=0003 Vendor=046d Product=c52b Version=1200
N: Name="Logitech USB Optical Mouse"
H: Handlers=event3 mouse0

I: Bus=0003 Vendor=046d Product=c31c Version=0111
N: Name="USB Keyboard"
H: Handlers=sysrq kbd event4
'''

    def test_parser_detects_gamepads_touchpads_mice_and_keyboards(self):
        result = app.parse_input_devices(self.SAMPLE)
        self.assertEqual(len(result), 4)
        self.assertEqual(result[0]["type"], "controller/joystick")
        self.assertEqual(result[1]["type"], "touchscreen/touchpad")
        self.assertEqual(result[2]["type"], "mouse")
        self.assertEqual(result[3]["type"], "keyboard")

    def test_parser_does_not_return_serial_number_or_event_payloads(self):
        result = app.parse_input_devices(self.SAMPLE + "U: Uniq=PRIVATE-SERIAL\\n")
        self.assertNotIn("PRIVATE-SERIAL", repr(result))
        self.assertNotIn("key presses", repr(result).lower())

    def test_input_report_handles_missing_proc_and_sysfs_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            result = app.input_device_report(root / "missing", root / "input",
                                             root / "hidraw", root / "modules")
        self.assertEqual(result["input_devices"], [])
        self.assertEqual(result["hidraw_devices"], [])
        self.assertEqual(result["usb_devices"], [])
        self.assertEqual(result["bluetooth_devices"], [])
        self.assertEqual(result["sdl_gamepad_devices"], [])
        self.assertEqual(result["loaded_input_modules"], [])
        self.assertIn("does not record keystrokes", result["note"])


class PrefixAndLaunchTests(unittest.TestCase):
    def test_prefix_name_validation_blocks_path_traversal(self):
        with self.assertRaises(ValueError):
            app.prefix_path("../../etc")
        with self.assertRaises(ValueError):
            app.prefix_path("bad name")

    def test_environment_uses_managed_prefix_and_quiet_graphics_logging(self):
        with patch.object(app, "PREFIX_ROOT", Path("/tmp/flash-prefixes")):
            env, requested = app.build_game_environment("default")
        self.assertEqual(env["WINEPREFIX"], "/tmp/flash-prefixes/default")
        self.assertEqual(env["WINEDEBUG"], "-all")
        self.assertEqual(env["DXVK_LOG_LEVEL"], "none")
        self.assertEqual(env["VKD3D_DEBUG"], "none")
        self.assertIn("MESA_SHADER_CACHE_MAX_SIZE", env)
        self.assertEqual(requested, [])

    def test_performance_mode_requires_gamemode_and_mangohud_only_when_selected(self):
        with patch.object(app.shutil, "which", side_effect=lambda name: f"/usr/bin/{name}" if name in {"gamemoderun", "mangohud"} else None):
            env, requested = app.build_game_environment(performance=True, mangohud=True, fps_limit=90)
        self.assertEqual(requested, ["gamemoderun", "mangohud"])
        self.assertEqual(env["MANGOHUD"], "1")
        self.assertEqual(env["MANGOHUD_CONFIG"], "fps_limit=90,no_display=0")

    def test_invalid_fps_cap_is_rejected(self):
        for value in (-1, 1, 500, True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                app.build_game_environment(fps_limit=value)

    def test_extra_environment_variables_are_restricted(self):
        with self.assertRaises(ValueError):
            app.build_game_environment(extra_env={"LD_PRELOAD;rm": "bad"})

    def test_dry_run_shows_launch_command_without_wine_installed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            prefix = root / "prefixes" / "default"
            prefix.mkdir(parents=True)
            exe = root / "Test Game.exe"
            exe.write_bytes(b"MZ")
            with patch.object(app, "PREFIX_ROOT", root / "prefixes"), \
                 patch.object(app.shutil, "which", return_value=None):
                result = app.launch_game(str(exe), ["-windowed"], dry_run=True)
        self.assertEqual(result, 0)

    def test_prefix_initializer_refuses_symbolic_link(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            real = root / "real"
            real.mkdir()
            link = root / "link"
            link.symlink_to(real, target_is_directory=True)
            with patch.object(app, "PREFIX_ROOT", root):
                with self.assertRaisesRegex(RuntimeError, "symbolic-link prefix"):
                    app.initialize_prefix("link")

    def test_launch_requires_existing_managed_prefix_and_exe(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with patch.object(app, "PREFIX_ROOT", root):
                with self.assertRaisesRegex(RuntimeError, "Run 'init'"):
                    app.launch_game("/tmp/game.exe", [])
                prefix = root / "default"
                prefix.mkdir()
                with self.assertRaisesRegex(ValueError, "existing Windows .exe"):
                    app.launch_game("/does/not/exist.exe", [])


class ProtonRunnerTests(unittest.TestCase):
    def test_discovers_steam_proton_in_common_library(self):
        import tempfile
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "Steam"
            runner = root / "steamapps" / "common" / "Proton Experimental" / "proton"
            runner.parent.mkdir(parents=True)
            runner.write_text("#!/bin/sh\\n", encoding="utf-8")
            runner.chmod(0o755)
            results = app.discover_proton_runtimes((root,))
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["name"], "Proton Experimental")
        self.assertEqual(results[0]["path"], str(runner.resolve()))

    def test_proton_prefix_is_isolated_from_regular_wine_prefix(self):
        import tempfile
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with patch.object(app, "PREFIX_ROOT", root):
                compat = app.prepare_proton_prefix("test-game")
            self.assertEqual(compat, root / "test-game" / "proton-compatdata")
            self.assertTrue((compat.parent).is_dir())
            self.assertFalse((compat / "system.reg").exists())

    def test_unknown_proton_tool_is_rejected(self):
        with patch.object(app, "discover_proton_runtimes", return_value=[
            {"name":"Proton 10","path":"/tmp/Proton10/proton","steam_root":"/tmp/Steam"}
        ]):
            with self.assertRaises(RuntimeError):
                app.resolve_proton_runtime("missing-tool")


class AntiCheatPreflightTests(unittest.TestCase):
    def test_detects_easy_anti_cheat_and_battleye_as_conditional_proton(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "EasyAntiCheat").mkdir()
            (root / "EasyAntiCheat" / "EasyAntiCheat_EOS_Setup.exe").write_bytes(b"MZ")
            (root / "BattlEye").mkdir()
            (root / "BattlEye" / "BEService.exe").write_bytes(b"MZ")
            report = app.anti_cheat_preflight(str(root))
        self.assertEqual(report["classification"], "conditional-proton")
        names = {item["name"] for item in report["detected"]}
        self.assertEqual(names, {"Easy Anti-Cheat (EAC)", "BattlEye"})
        self.assertIn("publisher enables", report["recommendation"])

    def test_detects_windows_kernel_driver_marker_and_recommends_native_windows(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "vgk.sys").write_bytes(b"driver")
            report = app.anti_cheat_preflight(str(root))
        self.assertEqual(report["classification"], "windows-kernel-or-driver")
        self.assertIn("vgk.sys", report["windows_driver_files"])
        self.assertIn("native Windows", report["recommendation"])

    def test_generic_vendor_protection_requires_publisher_verification(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "XIGNCODE").mkdir()
            (root / "XIGNCODE" / "xigncode.log").write_text("not parsed")
            report = app.anti_cheat_preflight(str(root))
        self.assertEqual(report["classification"], "publisher-verification-required")
        self.assertEqual(report["detected"][0]["key"], "xigncode")

    def test_no_signatures_is_not_reported_as_proof_of_no_anticheat(self):
        with tempfile.TemporaryDirectory() as temp:
            report = app.anti_cheat_preflight(temp)
        self.assertEqual(report["classification"], "no-known-signature")
        self.assertIn("not proof", report["recommendation"])

    def test_scanner_rejects_missing_and_symlink_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            missing = root / "missing"
            with self.assertRaises(ValueError):
                app.anti_cheat_preflight(str(missing))
            real = root / "real"
            real.mkdir()
            link = root / "link"
            link.symlink_to(real, target_is_directory=True)
            with self.assertRaises(ValueError):
                app.anti_cheat_preflight(str(link))

    def test_scanner_is_metadata_only_and_explicitly_never_tampers(self):
        with tempfile.TemporaryDirectory() as temp:
            report = app.anti_cheat_preflight(temp)
        self.assertIn("never disables", report["policy"])
        self.assertTrue(report["limitations"])


    def test_eac_windows_driver_filename_does_not_override_conditional_proton_status(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "EasyAntiCheat_EOS.sys").write_bytes(b"driver")
            report = app.anti_cheat_preflight(str(root))
        self.assertEqual(report["classification"], "conditional-proton")
        self.assertEqual(report["windows_driver_files"], [])




class OptionalProbeResilienceTests(unittest.TestCase):
    def test_input_device_report_survives_optional_command_timeouts(self):
        with tempfile.TemporaryDirectory() as temp:
            missing = Path(temp) / "missing"
            def available(command):
                return "/usr/bin/" + command if command in {"lsusb", "bluetoothctl", "sdl2-jstest"} else None
            with patch.object(app.shutil, "which", side_effect=available), \
                 patch.object(app, "run_command", side_effect=app.subprocess.TimeoutExpired("probe", timeout=1)):
                report = app.input_device_report(missing, missing, missing, missing)
        self.assertEqual(report["usb_devices"], [])
        self.assertEqual(report["bluetooth_devices"], [])
        self.assertEqual(report["sdl_gamepad_devices"], [])

    def test_performance_report_has_safe_empty_hardware_fallbacks(self):
        with patch.object(app.shutil, "which", return_value=None):
            report = app.performance_report(
                proc_root=Path("/flash-test-no-proc"),
                sys_root=Path("/flash-test-no-sys"),
                sample_interval=0,
            )
        self.assertIn("cpu", report)
        self.assertIn("memory", report)
        self.assertIn("gpus", report)
        self.assertEqual(report["gpus"], [])
        self.assertIsNone(report["cpu"]["usage_percent"])

    def test_compatibility_report_reports_missing_tools_without_failing(self):
        with patch.object(app.shutil, "which", return_value=None):
            report = app.compatibility_report()
        self.assertIn("checks", report)
        self.assertIn("graphics_diagnostics", report)
        self.assertTrue(any(item["name"] == "Wine" for item in report["checks"]))




class ProtonDefaultAndExeAssociationTests(unittest.TestCase):
    def test_discovers_proton_in_secondary_steam_library(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "Steam"
            secondary = Path(temp) / "Games" / "SteamLibrary"
            root.mkdir()
            common = secondary / "steamapps" / "common" / "Proton Experimental"
            common.mkdir(parents=True)
            runner = common / "proton"
            runner.write_text("#!/bin/sh\\n", encoding="utf-8")
            runner.chmod(0o755)
            (root / "steamapps").mkdir()
            (root / "steamapps" / "libraryfolders.vdf").write_text(
                '"libraryfolders" { "0" { "path" "' + str(root) +
                '" } "1" { "path" "' + str(secondary) + '" } }',
                encoding="utf-8")
            found = app.discover_proton_runtimes((root,))
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["name"], "Proton Experimental")

    def test_default_game_runner_prefers_proton_when_runtime_exists(self):
        with patch.object(app, "discover_proton_runtimes", return_value=[
            {"name":"Proton Experimental","path":"/steam/Proton Experimental/proton","steam_root":"/steam"}
        ]):
            self.assertEqual(app.default_game_runner(), "proton")

    def test_default_game_runner_falls_back_to_wine_if_proton_is_missing(self):
        with patch.object(app, "discover_proton_runtimes", return_value=[]):
            self.assertEqual(app.default_game_runner(), "wine")


    def test_proton_launch_uses_umu_runtime_when_available(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            exe = root / "Game.exe"
            exe.write_bytes(b"MZ")
            runtime = {"name":"Proton Experimental",
                       "path":"/steam/steamapps/common/Proton Experimental/proton",
                       "steam_root":"/steam"}
            which = lambda command: "/usr/bin/umu-run" if command == "umu-run" else None
            with patch.object(app, "PREFIX_ROOT", root / "prefixes"), \\
                 patch.object(app, "resolve_proton_runtime", return_value=runtime), \\
                 patch.object(app.shutil, "which", side_effect=which), \\
                 patch.object(app.subprocess, "call", return_value=0) as call:
                result = app.launch_game(str(exe), [], name="test-exe", runner="proton")
        self.assertEqual(result, 0)
        command = call.call_args.args[0]
        environment = call.call_args.kwargs["env"]
        self.assertEqual(command[0], "/usr/bin/umu-run")
        self.assertEqual(environment["GAMEID"], "flash-test-exe")
        self.assertEqual(environment["PROTONPATH"], "/steam/steamapps/common/Proton Experimental")
        self.assertTrue(environment["WINEPREFIX"].endswith("/test-exe/proton-compatdata/pfx"))

    def test_open_windows_executable_routes_through_proton(self):
        with tempfile.TemporaryDirectory() as temp:
            exe = Path(temp) / "Setup.exe"
            exe.write_bytes(b"MZ")
            with patch.object(app, "discover_proton_runtimes", return_value=[
                {"name":"Proton Experimental","path":"/steam/Proton Experimental/proton","steam_root":"/steam"}
            ]), patch.object(app.shutil, "which", return_value=None), \\
                 patch.object(app, "launch_game", return_value=0) as launch:
                result = app.open_windows_executable(str(exe))
        self.assertEqual(result, 0)
        self.assertEqual(launch.call_args.kwargs["runner"], "proton")
        self.assertEqual(launch.call_args.kwargs["name"], "exe-default")

    def test_open_windows_executable_rejects_non_exe_files(self):
        with tempfile.TemporaryDirectory() as temp:
            file_path = Path(temp) / "installer.msi"
            file_path.write_bytes(b"MSI")
            with self.assertRaises(ValueError):
                app.open_windows_executable(str(file_path))

    def test_open_windows_executable_requests_steam_proton_when_runtime_is_missing(self):
        with tempfile.TemporaryDirectory() as temp:
            exe = Path(temp) / "Setup.exe"
            exe.write_bytes(b"MZ")
            with patch.object(app, "discover_proton_runtimes", return_value=[]), \\
                 patch.object(app.shutil, "which", return_value="/usr/bin/steam"), \\
                 patch.object(app.subprocess, "Popen") as popen:
                with self.assertRaisesRegex(RuntimeError, "Proton Experimental"):
                    app.open_windows_executable(str(exe))
        self.assertEqual(popen.call_args.args[0], ["/usr/bin/steam", "steam://install/1493710"])



class ProtonDefaultAndExeAssociationTests(unittest.TestCase):
    def test_discovers_proton_in_secondary_steam_library(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "Steam"
            secondary = Path(temp) / "Games" / "SteamLibrary"
            root.mkdir()
            common = secondary / "steamapps" / "common" / "Proton Experimental"
            common.mkdir(parents=True)
            runner = common / "proton"
            runner.write_text("#!/bin/sh\\n", encoding="utf-8")
            runner.chmod(0o755)
            (root / "steamapps").mkdir()
            (root / "steamapps" / "libraryfolders.vdf").write_text(
                '"libraryfolders" { "0" { "path" "' + str(root) +
                '" } "1" { "path" "' + str(secondary) + '" } }',
                encoding="utf-8")
            found = app.discover_proton_runtimes((root,))
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["name"], "Proton Experimental")
        self.assertEqual(found[0]["library_root"], str(secondary.resolve()))

    def test_default_game_runner_prefers_proton_when_runtime_exists(self):
        with patch.object(app, "discover_proton_runtimes", return_value=[
            {"name":"Proton Experimental","path":"/steam/Proton Experimental/proton","steam_root":"/steam"}
        ]):
            self.assertEqual(app.default_game_runner(), "proton")

    def test_default_game_runner_falls_back_to_wine_if_proton_is_missing(self):
        with patch.object(app, "discover_proton_runtimes", return_value=[]):
            self.assertEqual(app.default_game_runner(), "wine")

    def test_open_windows_executable_routes_through_proton(self):
        with tempfile.TemporaryDirectory() as temp:
            exe = Path(temp) / "Setup.exe"
            exe.write_bytes(b"MZ")
            with patch.object(app, "discover_proton_runtimes", return_value=[
                {"name":"Proton Experimental","path":"/steam/Proton Experimental/proton","steam_root":"/steam"}
            ]), patch.object(app.shutil, "which", return_value=None), \\
                 patch.object(app, "launch_game", return_value=0) as launch:
                result = app.open_windows_executable(str(exe))
        self.assertEqual(result, 0)
        self.assertEqual(launch.call_args.kwargs["runner"], "proton")
        self.assertEqual(launch.call_args.kwargs["name"], "exe-default")

    def test_open_windows_executable_rejects_non_exe_files(self):
        with tempfile.TemporaryDirectory() as temp:
            file_path = Path(temp) / "installer.msi"
            file_path.write_bytes(b"MSI")
            with self.assertRaises(ValueError):
                app.open_windows_executable(str(file_path))

    def test_open_windows_executable_requests_steam_proton_when_runtime_is_missing(self):
        with tempfile.TemporaryDirectory() as temp:
            exe = Path(temp) / "Setup.exe"
            exe.write_bytes(b"MZ")
            with patch.object(app, "discover_proton_runtimes", return_value=[]), \\
                 patch.object(app.shutil, "which", return_value="/usr/bin/steam"), \\
                 patch.object(app.subprocess, "Popen") as popen:
                with self.assertRaisesRegex(RuntimeError, "Proton Experimental"):
                    app.open_windows_executable(str(exe))
        self.assertEqual(popen.call_args.args[0], ["/usr/bin/steam", "steam://install/1493710"])

    def test_run_defaults_to_proton_when_available_and_allows_explicit_wine(self):
        with patch.object(app, "default_game_runner", return_value="proton"), \\
             patch.object(app, "launch_game", return_value=0) as launch:
            self.assertEqual(app.main(["run", "/tmp/Game.exe"]), 0)
            self.assertEqual(launch.call_args.kwargs["runner"], "proton")
            self.assertEqual(app.main(["run", "--wine", "/tmp/Game.exe"]), 0)
            self.assertEqual(launch.call_args.kwargs["runner"], "wine")


if __name__ == "__main__":
    unittest.main()
