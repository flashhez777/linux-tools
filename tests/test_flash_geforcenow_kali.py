#!/usr/bin/env python3
"""Unit tests for FLASH GeForce NOW Kali launcher helpers."""
from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import patch
import importlib.util

APP_PATH = Path(__file__).resolve().parents[1] / "flash-geforcenow-kali.py"
SPEC = importlib.util.spec_from_file_location("flash_geforcenow_kali", APP_PATH)
app = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(app)


class NetworkParserTests(unittest.TestCase):
    def test_parse_default_route_extracts_device_source_and_gateway(self):
        result = app.parse_default_route("1.1.1.1 via 192.168.1.1 dev wlan0 src 192.168.1.44 uid 1000")
        self.assertEqual(result, {"interface": "wlan0", "source_ip": "192.168.1.44", "gateway": "192.168.1.1"})

    def test_parse_default_route_handles_missing_fields(self):
        self.assertEqual(app.parse_default_route("unreachable"), {"interface": None, "source_ip": None, "gateway": None})

    def test_parse_ping_summary_reads_loss_and_rtt(self):
        output = "8 packets transmitted, 8 received, 0% packet loss, time 7010ms\nrtt min/avg/max/mdev = 12.100/15.250/21.000/2.500 ms"
        result = app.parse_ping_summary(output)
        self.assertEqual(result["packet_loss_percent"], 0.0)
        self.assertEqual(result["rtt_avg_ms"], 15.25)
        self.assertEqual(result["rtt_deviation_ms"], 2.5)

    def test_parse_ping_summary_tolerates_unavailable_statistics(self):
        result = app.parse_ping_summary("ping: network unreachable")
        self.assertIsNone(result["packet_loss_percent"])
        self.assertIsNone(result["rtt_avg_ms"])

    def test_bandwidth_recommendations_match_published_thresholds(self):
        self.assertIn("below NVIDIA's 15 Mbps HD baseline", app.bandwidth_recommendation(10))
        self.assertIn("25 Mbps FHD baseline", app.bandwidth_recommendation(20))
        self.assertIn("35 Mbps QHD/120 FPS baseline", app.bandwidth_recommendation(30))
        self.assertIn("FHD/240 FPS baseline", app.bandwidth_recommendation(40))
        self.assertIn("45 Mbps 4K/120 FPS baseline", app.bandwidth_recommendation(40))
        self.assertIn("55 Mbps QHD/240 or FHD/360 FPS target", app.bandwidth_recommendation(50))
        self.assertIn("65 Mbps 5K/120 FPS baseline", app.bandwidth_recommendation(60))
        self.assertIn("5K/120 FPS bandwidth baseline", app.bandwidth_recommendation(70))


class ControllerBridgeInfoTests(unittest.TestCase):
    def test_controller_repair_prefers_adjacent_release_installer(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            local = root / app.CONTROLLER_BRIDGE_INSTALLER_NAME
            local.write_text("#!/usr/bin/env bash\\n", encoding="utf-8")
            fake_app = root / "flash-geforcenow-kali.py"
            with patch.object(app, "__file__", str(fake_app)):
                install = app.controller_bridge_install_command()
                uninstall = app.controller_bridge_install_command(uninstall=True)
        self.assertIn(f"bash {local}", install)
        self.assertNotIn(app.CONTROLLER_BRIDGE_INSTALLER_URL, install)
        self.assertIn("FLASH_GFN_RAW_BASE=", install)
        self.assertNotIn("sudo env", install)
        self.assertIn(f"bash {local} --uninstall", uninstall)

    def test_controller_repair_falls_back_to_main_url_without_adjacent_installer(self):
        with tempfile.TemporaryDirectory() as temporary:
            fake_app = Path(temporary) / "flash-geforcenow-kali.py"
            with patch.object(app, "__file__", str(fake_app)):
                command = app.controller_bridge_install_command()
        self.assertIn(app.CONTROLLER_BRIDGE_INSTALLER_URL, command)
        self.assertIn("curl -fsSL --retry 3", command)
        self.assertIn("FLASH_GFN_RAW_BASE=", command)
        self.assertNotIn("sudo env", command)


    def test_controller_service_inactive_message_is_exact_and_shown_at_gui_startup(self):
        expected = (
            "[FLASH][WARN] Unified FLASH UHID controller service is not active. "
            "Use --install-controller-bridge to install the kernel HID/evdev/joydev bridge."
        )
        self.assertEqual(app.CONTROLLER_BRIDGE_INFO, expected)
        with patch.object(app.shutil, "which", return_value="/usr/bin/systemctl"), \
             patch.object(app, "run_command", return_value=type("R", (), {
                 "returncode": 3, "stdout": "inactive\\n", "stderr": ""
             })()):
            self.assertEqual(app.controller_bridge_startup_message(), expected)
        import inspect
        self.assertIn("self._write(controller_bridge_startup_message())", inspect.getsource(app.FlashApp.__init__))

    def test_active_unified_controller_service_requires_published_readable_virtual_nodes(self):
        proc_devices = "\n".join((
            "I: Bus=0006 Vendor=045e Product=028e Version=0114",
            'N: Name="FLASH GeForce NOW HID Controller"',
            "H: Handlers=event7 js0",
        ))
        with patch.object(app.shutil, "which", return_value="/usr/bin/systemctl"), \
             patch.object(app, "run_command", return_value=type("R", (), {
                 "returncode": 0, "stdout": "active", "stderr": ""
             })()) as run, \
             patch.object(app.Path, "read_text", return_value=proc_devices), \
             patch.object(app.os, "access", return_value=True):
            message = app.controller_bridge_startup_message()
        self.assertIn("[FLASH][OK]", message)
        self.assertIn("1 virtual controller(s)", message)
        self.assertIn("evdev and joydev", message)
        self.assertIn("--device=input", message)
        run.assert_called_once_with(
            ["/usr/bin/systemctl", "is-active", "flash-geforce-now-controller.service"],
            timeout=5,
        )

    def test_controller_status_warns_when_service_has_no_virtual_gamepad(self):
        with patch.object(app.shutil, "which", return_value="/usr/bin/systemctl"), \
             patch.object(app, "run_command", return_value=type("R", (), {
                 "returncode": 0, "stdout": "active", "stderr": ""
             })()), \
             patch.object(app.Path, "read_text", return_value=""):
            message = app.controller_bridge_startup_message()
        self.assertIn("no FLASH virtual gamepad", message)

    def test_controller_status_warns_when_gamepad_nodes_are_not_readable(self):
        proc_devices = "\n".join((
            'N: Name="FLASH GeForce NOW HID Controller"',
            "H: Handlers=event7 js0",
        ))
        with patch.object(app.shutil, "which", return_value="/usr/bin/systemctl"), \
             patch.object(app, "run_command", return_value=type("R", (), {
                 "returncode": 0, "stdout": "active", "stderr": ""
             })()), \
             patch.object(app.Path, "read_text", return_value=proc_devices), \
             patch.object(app.os, "access", return_value=False):
            message = app.controller_bridge_startup_message()
        self.assertIn("not readable", message)
        self.assertIn("/dev/input/event7", message)


    def test_missing_systemctl_returns_actionable_unified_service_message(self):
        with patch.object(app.shutil, "which", return_value=None):
            self.assertEqual(app.controller_bridge_startup_message(), app.CONTROLLER_BRIDGE_INFO)


class ControllerPublicationTests(unittest.TestCase):
    def test_parses_flash_virtual_hid_event_and_joydev_handlers(self):
        contents = "\n".join((
            'N: Name="FLASH GeForce NOW HID Controller"',
            "H: Handlers=kbd event7 js0",
            "",
            'N: Name="Unrelated keyboard"',
            "H: Handlers=event1",
        ))
        self.assertEqual(
            app.parse_flash_virtual_gamepads(contents),
            [{
                "name": "FLASH GeForce NOW HID Controller",
                "event_nodes": ["event7"],
                "js_nodes": ["js0"],
            }],
        )

    def test_ignores_flash_like_but_non_owned_virtual_names(self):
        contents = "\n".join((
            'N: Name="FLASH Custom Keyboard"',
            "H: Handlers=event7 js0",
        ))
        self.assertEqual(app.parse_flash_virtual_gamepads(contents), [])



class KernelHidManagerStatusTests(unittest.TestCase):
    def write_report(self, path: Path, *, generated_at: int, ready: bool = True):
        report = {
            "schema": 1,
            "manager": "FLASH_HID_KERNEL_MANAGER_V1",
            "generated_at": generated_at,
            "ready": ready,
            "uhid_device": True,
            "input_handlers": {"evdev": True, "joydev": True},
            "modules": {"uhid": "loaded", "evdev": "loaded", "joydev": "loaded"},
            "controller_count": 1,
            "controllers": [{
                "name": "Xbox Wireless Controller",
                "family": "xbox",
                "bus": "USB",
                "vendor_hex": "045e",
                "product_hex": "0b13",
                "kernel_driver": "xpad",
            }],
        }
        path.write_text(json.dumps(report), encoding="utf-8")

    def test_ready_status_reports_detected_usb_identity_and_bound_kernel_driver(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "status.json"
            self.write_report(path, generated_at=1000)
            message = app.controller_kernel_sync_status(path, now=1040)
        self.assertIn("[FLASH][OK]", message)
        self.assertIn("045e:0b13", message)
        self.assertIn("driver=xpad", message)
        self.assertIn("--device=input", message)

    def test_missing_manager_report_is_explained_without_blocking_launch(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "missing.json"
            message = app.controller_kernel_sync_status(path, now=1040)
        self.assertIn("no status report", message)
        self.assertIn("install/repair", message.casefold())

    def test_stale_manager_report_is_not_mistaken_for_live_controller_sync(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "status.json"
            self.write_report(path, generated_at=1000)
            message = app.controller_kernel_sync_status(path, now=1200)
        self.assertIn("stale", message)
        self.assertIn("flash-hid-kernel-manager.service", message)

    def test_missing_kernel_modules_are_reported_as_not_ready(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "status.json"
            self.write_report(path, generated_at=1000, ready=False)
            report = json.loads(path.read_text(encoding="utf-8"))
            report["modules"]["uhid"] = "unavailable"
            path.write_text(json.dumps(report), encoding="utf-8")
            message = app.controller_kernel_sync_status(path, now=1010)
        self.assertIn("not ready", message)
        self.assertIn("uhid", message)


class NativeFlatpakControllerAccessTests(unittest.TestCase):
    def test_parses_supported_flatpak_version_formats(self):
        self.assertEqual(app.parse_flatpak_version("Flatpak 1.16.2"), (1, 16, 2))
        self.assertEqual(app.parse_flatpak_version("flatpak 1.15.6-1"), (1, 15, 6))
        self.assertIsNone(app.parse_flatpak_version("Flatpak unknown"))

    def test_native_command_grants_only_input_device_access(self):
        self.assertEqual(
            app.build_native_flatpak_command("/usr/bin/flatpak", "Flatpak 1.16.2"),
            ["/usr/bin/flatpak", "run", "--device=input", app.APP_ID],
        )

    def test_native_command_rejects_flatpak_without_narrow_input_permission(self):
        with self.assertRaisesRegex(RuntimeError, "--device=all"):
            app.build_native_flatpak_command("/usr/bin/flatpak", "Flatpak 1.14.10")

    def test_native_command_rejects_unparseable_flatpak_version(self):
        with self.assertRaisesRegex(RuntimeError, "Could not determine"):
            app.build_native_flatpak_command("/usr/bin/flatpak", "Flatpak development build")


class GamepadTests(unittest.TestCase):
    def test_detects_js_handler_and_named_gamepads(self):
        contents = '''I: Bus=0003 Vendor=045e Product=0b13 Version=0111
N: Name="Xbox Wireless Controller"
H: Handlers=event7 js0

I: Bus=0011 Vendor=0001 Product=0001 Version=ab83
N: Name="AT Translated Set 2 keyboard"
H: Handlers=event1

I: Bus=0005 Vendor=054c Product=0ce6 Version=0100
N: Name="Wireless Controller"
H: Handlers=event9 js1
'''
        result = app.parse_linux_gamepads(contents)
        self.assertEqual([item["name"] for item in result], ["Xbox Wireless Controller", "Wireless Controller"])
        self.assertIn("js0", result[0]["nodes"])

    def test_gamepad_test_page_uses_gamepad_api_without_remote_scripts(self):
        html = app.gamepad_tester_html()
        self.assertIn("navigator.getGamepads", html)
        self.assertIn("gamepadconnected", html)
        self.assertNotIn("https://", html)

    def test_gamepad_test_page_reports_standard_mapping_and_controller_family_buttons(self):
        html = app.gamepad_tester_html()
        self.assertIn("p.mapping==='standard'", html)
        self.assertIn("A / Cross (bottom)", html)
        self.assertIn("B / Circle (right)", html)
        self.assertIn("X / Square (left)", html)
        self.assertIn("Y / Triangle (top)", html)
        self.assertIn("Left stick X", html)
        self.assertIn("Right stick Y", html)


class SafeTuningTests(unittest.TestCase):
    def test_wifi_tuning_refuses_ethernet_without_privileged_write(self):
        with patch.object(app, "detect_default_interface", return_value={"interface": "enp1s0"}), \
             patch.object(app, "_privileged_iw") as privileged:
            with self.assertRaisesRegex(RuntimeError, "not Wi-Fi"):
                app.apply_wifi_low_latency()
            privileged.assert_not_called()

    def test_restore_without_backup_is_a_noop(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(app, "WIFI_STATE_FILE", Path(temp) / "wifi.json"):
            self.assertIn("nothing was changed", app.restore_wifi_power_save())

    def test_wifi_tuning_saves_original_state_before_changing_it(self):
        with tempfile.TemporaryDirectory() as temp:
            backup = Path(temp) / "wifi.json"
            with patch.object(app, "WIFI_STATE_FILE", backup), \
                 patch.object(app, "detect_default_interface", return_value={"interface": "wlan0"}), \
                 patch.object(app, "is_wireless", return_value=True), \
                 patch.object(app, "current_wifi_power_save", return_value="on"), \
                 patch.object(app, "_privileged_iw", return_value=type("R", (), {"returncode": 0, "stderr": "", "stdout": ""})()) as privileged:
                message = app.apply_wifi_low_latency()
                self.assertTrue(backup.is_file())
                self.assertEqual(__import__("json").loads(backup.read_text())["original_power_save"], "on")
                privileged.assert_called_once_with(["dev", "wlan0", "set", "power_save", "off"])
                self.assertIn("increases power use", message)


    def test_wifi_tuning_is_idempotent_when_flash_already_disabled_power_save(self):
        with tempfile.TemporaryDirectory() as temp:
            backup = Path(temp) / "wifi.json"
            backup.write_text('{"interface": "wlan0", "original_power_save": "on"}', encoding="utf-8")
            with patch.object(app, "WIFI_STATE_FILE", backup), \
                 patch.object(app, "detect_default_interface", return_value={"interface": "wlan0"}), \
                 patch.object(app, "is_wireless", return_value=True), \
                 patch.object(app, "current_wifi_power_save", return_value="off"), \
                 patch.object(app, "_privileged_iw") as privileged:
                message = app.apply_wifi_low_latency()

            privileged.assert_not_called()
            self.assertIn("already disabled by FLASH", message)
            self.assertEqual(__import__("json").loads(backup.read_text())["original_power_save"], "on")

    def test_wifi_tuning_reuses_backup_when_power_save_was_reenabled_manually(self):
        with tempfile.TemporaryDirectory() as temp:
            backup = Path(temp) / "wifi.json"
            backup.write_text('{"interface": "wlan0", "original_power_save": "on"}', encoding="utf-8")
            with patch.object(app, "WIFI_STATE_FILE", backup), \
                 patch.object(app, "detect_default_interface", return_value={"interface": "wlan0"}), \
                 patch.object(app, "is_wireless", return_value=True), \
                 patch.object(app, "current_wifi_power_save", return_value="on"), \
                 patch.object(app, "_privileged_iw", return_value=type("R", (), {"returncode": 0, "stderr": "", "stdout": ""})()) as privileged:
                message = app.apply_wifi_low_latency()

            privileged.assert_called_once_with(["dev", "wlan0", "set", "power_save", "off"])
            self.assertIn("Disabled Wi-Fi power save", message)
            self.assertEqual(__import__("json").loads(backup.read_text())["original_power_save"], "on")

    def test_freedesktop_runtime_metadata_is_parsed_from_nvidia_app_manifest(self):
        metadata = "[Application]\nruntime=org.freedesktop.Platform/x86_64/26.08\n"
        self.assertEqual(
            app.parse_freedesktop_runtime_ref(metadata),
            "org.freedesktop.Platform//26.08",
        )

    def test_freedesktop_runtime_eol_dates_follow_the_published_two_year_cycle(self):
        self.assertEqual(app.freedesktop_runtime_eol_date("24.08").isoformat(), "2026-10-01")
        self.assertEqual(app.freedesktop_runtime_eol_date("25.08").isoformat(), "2027-10-01")
        self.assertEqual(app.freedesktop_runtime_eol_date("26.08").isoformat(), "2028-10-01")
        self.assertFalse(app.freedesktop_runtime_is_supported("24.08", as_of=app.date(2026, 12, 24)))
        self.assertTrue(app.freedesktop_runtime_is_supported("25.08", as_of=app.date(2026, 12, 24)))
        self.assertTrue(app.freedesktop_runtime_is_supported("26.08", as_of=app.date(2026, 12, 24)))

    def test_install_uses_nvidias_official_flatpak_flow_and_streams_download_progress(self):
        responses = [
            type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})(),
            type("R", (), {"returncode": 0, "stdout": "com.nvidia.geforcenow installed", "stderr": ""})(),
        ]
        with patch.object(app.shutil, "which", return_value="/usr/bin/flatpak"), \
             patch.object(app, "run_command", side_effect=responses) as run, \
             patch.object(app, "run_command_stream", return_value=type("R", (), {"returncode": 0})()) as stream:
            message = app.install_official_client()

        self.assertIn("Installed/updated NVIDIA's official GeForce NOW Flatpak", message)
        self.assertIn("verified", message.lower())
        calls = [call.args[0] for call in run.call_args_list]
        self.assertEqual(calls, [
            ["flatpak", "remote-add", "--user", "--if-not-exists", app.FLATPAK_REMOTE, app.FLATPAK_REMOTE_URL],
            ["flatpak", "info", "--user", app.APP_ID],
        ])
        stream.assert_called_once_with(
            ["flatpak", "install", "--user", "--assumeyes", "--or-update", app.FLATPAK_REMOTE, app.APP_ID],
            timeout=3600,
        )
        self.assertNotIn(app.FLATHUB_REMOTE, [arg for call in stream.call_args_list for arg in call.args[0]])

    def test_install_fails_when_flatpak_does_not_register_the_native_app(self):
        responses = [
            type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})(),
            type("R", (), {"returncode": 1, "stdout": "", "stderr": "application ref not installed"})(),
        ]
        with patch.object(app.shutil, "which", return_value="/usr/bin/flatpak"), \
             patch.object(app, "run_command", side_effect=responses), \
             patch.object(app, "run_command_stream", return_value=type("R", (), {"returncode": 0})()):
            with self.assertRaisesRegex(RuntimeError, "verification failed for com.nvidia.geforcenow"):
                app.install_official_client()

    def test_install_surfaces_flatpak_download_failure_without_suppressing_progress(self):
        with patch.object(app.shutil, "which", return_value="/usr/bin/flatpak"), \
             patch.object(app, "run_command", return_value=type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})()), \
             patch.object(app, "run_command_stream", side_effect=RuntimeError("Flatpak download failed")):
            with self.assertRaisesRegex(RuntimeError, "Flatpak download failed"):
                app.install_official_client()

    def test_run_command_stream_inherits_console_output(self):
        completed = app.subprocess.CompletedProcess(["flatpak", "install"], 0)
        with patch.object(app.subprocess, "run", return_value=completed) as run:
            result = app.run_command_stream(["flatpak", "install"], timeout=3600)
        self.assertEqual(result.returncode, 0)
        run.assert_called_once_with(["flatpak", "install"], timeout=3600, check=False)

    def test_launch_falls_back_to_flash_chromium_browser_when_flatpak_is_missing(self):
        with patch.object(app, "flatpak_installed", return_value=False), \
             patch.object(app, "launch_flash_browser", return_value="FLASH browser launched") as launch_browser:
            message = app.launch_native()
        launch_browser.assert_called_once_with(app.WEB_CLIENT_URL)
        self.assertIn("FLASH browser", message)

    def test_flash_browser_uses_an_isolated_chromium_app_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            profile = Path(temp) / "flash-profile"
            with patch.object(app, "BROWSER_PROFILE_DIR", profile), \
                 patch.object(app.shutil, "which", side_effect=lambda name: "/usr/bin/chromium" if name == "chromium" else None), \
                 patch.object(app.subprocess, "Popen") as popen:
                message = app.launch_flash_browser()
            self.assertTrue(profile.is_dir())
            self.assertEqual(profile.stat().st_mode & 0o777, 0o700)
            args = popen.call_args.args[0]
            self.assertEqual(args[0], "/usr/bin/chromium")
            self.assertIn("--app=" + app.WEB_CLIENT_URL, args)
            self.assertIn("--user-data-dir=" + str(profile), args)
            self.assertIn("--disable-extensions", args)
            self.assertIn("--disable-sync", args)
            self.assertIn("--enable-gamepad", args)
            self.assertIn("--no-first-run", args)
            self.assertIn("FLASH Chromium", message)

    def test_flash_browser_does_not_invoke_default_browser_handler(self):
        with tempfile.TemporaryDirectory() as temp, \
             patch.object(app, "BROWSER_PROFILE_DIR", Path(temp) / "profile"), \
             patch.object(app.shutil, "which", side_effect=lambda name: "/usr/bin/chromium" if name == "chromium" else None), \
             patch.object(app.subprocess, "Popen") as popen:
            app.launch_flash_browser()
        self.assertEqual(popen.call_count, 1)

    def test_flash_browser_rejects_non_https_urls_except_local_gamepad_tester(self):
        with patch.object(app.shutil, "which", return_value="/usr/bin/chromium"), \
             patch.object(app.subprocess, "Popen") as popen:
            with self.assertRaisesRegex(ValueError, "HTTPS"):
                app.launch_flash_browser("file:///etc/passwd")
            with self.assertRaisesRegex(ValueError, "HTTPS"):
                app.launch_flash_browser("http://example.com/")
        popen.assert_not_called()

    def test_flash_browser_refuses_symlinked_profile_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "target"
            target.mkdir()
            link = root / "profile"
            link.symlink_to(target, target_is_directory=True)
            with patch.object(app, "BROWSER_PROFILE_DIR", link), \
                 patch.object(app.shutil, "which", return_value="/usr/bin/chromium"), \
                 patch.object(app.subprocess, "Popen") as popen:
                with self.assertRaisesRegex(RuntimeError, "symbolic link"):
                    app.launch_flash_browser()
                popen.assert_not_called()

    def test_web_client_uses_the_canonical_nvidia_url(self):
        self.assertEqual(app.WEB_CLIENT_URL, "https://play.geforcenow.com/mall/")

    def test_nvidia_network_and_server_location_guides_use_real_support_articles(self):
        self.assertEqual(app.NETWORK_TEST_URL, "https://nvidia.custhelp.com/app/answers/detail/a_id/5224")
        self.assertEqual(app.SERVER_LOCATION_URL, "https://nvidia.custhelp.com/app/answers/detail/a_id/5283")
        self.assertIn("FLASH-QOS-SCHEDULER", app.QOS_SCHEDULER_DOCS_URL)

    def test_app_does_not_attempt_country_or_ip_spoofing(self):
        source = APP_PATH.read_text(encoding="utf-8").lower()
        self.assertNotIn("geolocation.override", source)
        self.assertNotIn("hosts_file", source)
        self.assertNotIn("ip spoof", source)




class NetworkQualityDiagnosticsTests(unittest.TestCase):
    def test_parses_wifi_retry_failure_and_average_signal_counters(self):
        output = (
            "signal avg: -54 dBm\n"
            "tx retries: 17\n"
            "tx failed: 2\n"
            "rx drop misc: 4\n"
        )
        self.assertEqual(app.parse_iw_station_stats(output), {
            "signal_avg_dbm": -54.0,
            "tx_retries": 17,
            "tx_failed": 2,
            "rx_drop_misc": 4,
        })

    def test_missing_wifi_station_counters_remain_unknown_not_zero(self):
        self.assertEqual(app.parse_iw_station_stats(""), {
            "signal_avg_dbm": None,
            "tx_retries": None,
            "tx_failed": None,
            "rx_drop_misc": None,
        })

    def test_parses_qdisc_drops_overlimits_requeues_and_backlog(self):
        result = app.parse_qdisc_stats(
            "qdisc cake 7e57: root dropped 3, overlimits 8 requeues 1\n"
            " Sent 1000 bytes 20 pkt (dropped 3, overlimits 8 requeues 1) backlog 4Kb 2p"
        )
        self.assertEqual(result["dropped"], 3)
        self.assertEqual(result["overlimits"], 8)
        self.assertEqual(result["requeues"], 1)
        self.assertEqual(result["backlog"], 4096)

    def test_read_interface_counters_rejects_unsafe_interface_names(self):
        self.assertEqual(app.read_interface_counters("../eth0"), {})
        self.assertEqual(app.read_interface_counters("eth0;touch /tmp/nope"), {})

    def test_network_optimizer_applies_wifi_adjustment_and_adaptive_qos_without_guessed_rates(self):
        with patch.object(app, "detect_default_interface", return_value={"interface": "wlan0"}), \
             patch.object(app, "is_wireless", return_value=True), \
             patch.object(app, "apply_wifi_low_latency", return_value="Wi-Fi power save disabled; backup saved.") as wifi, \
             patch.object(app, "qos_scheduler_is_active", return_value=False), \
             patch.object(app, "run_qos_installer", return_value="FLASH CAKE/fq_codel scheduler installed.") as qos:
            report = app.apply_network_optimizations()
        wifi.assert_called_once_with()
        qos.assert_called_once_with()
        self.assertIn("Wi-Fi power save disabled", report)
        self.assertIn("adaptive", report.lower())
        self.assertIn("Max bit rate on Auto", report)
        self.assertIn("Optimal Latency", report)
        self.assertIn("Optimal Quality", report)
        self.assertIn("L4S", report)
        self.assertIn("--restore-wifi", report)
        self.assertIn("--remove-qos-scheduler", report)
        self.assertNotIn("FLASH_QOS_UPLOAD_KBIT=", report)
        self.assertNotIn("bandwidth 100", report.lower())

    def test_network_optimizer_does_not_change_wifi_state_on_wired_connections(self):
        with patch.object(app, "detect_default_interface", return_value={"interface": "enp3s0"}), \
             patch.object(app, "is_wireless", return_value=False), \
             patch.object(app, "apply_wifi_low_latency") as wifi, \
             patch.object(app, "qos_scheduler_is_active", return_value=False), \
             patch.object(app, "run_qos_installer", return_value="QoS installed."):
            report = app.apply_network_optimizations()
        wifi.assert_not_called()
        self.assertIn("Wired/other interface detected", report)

    def test_network_optimizer_reports_qos_failure_without_claiming_it_was_installed(self):
        with patch.object(app, "detect_default_interface", return_value={"interface": "eth0"}), \
             patch.object(app, "is_wireless", return_value=False), \
             patch.object(app, "qos_scheduler_is_active", return_value=False), \
             patch.object(app, "run_qos_installer", side_effect=RuntimeError("policy authorization denied")):
            report = app.apply_network_optimizations()
        self.assertIn("Adaptive QoS was not installed", report)
        self.assertIn("authorization denied", report)
        self.assertIn("left as they were", report)





    def test_network_optimizer_skips_reinstall_when_adaptive_qos_is_already_active(self):
        with patch.object(app, "detect_default_interface", return_value={"interface": "eth0"}), \
             patch.object(app, "is_wireless", return_value=False), \
             patch.object(app, "qos_scheduler_is_active", return_value=True), \
             patch.object(app, "run_qos_installer") as qos:
            report = app.apply_network_optimizations()

        qos.assert_not_called()
        self.assertIn("already active", report)
        self.assertIn("skipped a redundant reinstall", report)


class GameModePerformanceTests(unittest.TestCase):
    def test_game_mode_wraps_nested_gamescope_command_when_available(self):
        command = ["/usr/bin/gamescope", "-f", "--", "flatpak", "run", app.APP_ID]
        with patch.object(app.shutil, "which", side_effect=lambda name: (
            "/usr/bin/gamemoderun" if name == "gamemoderun" else None
        )):
            wrapped, enabled = app.with_game_mode(command)
        self.assertEqual(wrapped, ["/usr/bin/gamemoderun", *command])
        self.assertTrue(enabled)

    def test_game_mode_falls_back_without_modifying_command_when_unavailable(self):
        command = ["flatpak", "run", app.APP_ID]
        with patch.object(app.shutil, "which", return_value=None):
            wrapped, enabled = app.with_game_mode(command)
        self.assertEqual(wrapped, command)
        self.assertFalse(enabled)

    def test_browser_auto_pipeline_optimizes_network_before_starting_client(self):
        operations = []
        def optimize():
            operations.append("network")
            return "network optimized"
        def launch(upscaler_filter=None):
            operations.append(("launch", upscaler_filter))
            return "browser started"
        with patch.object(app, "apply_network_optimizations", side_effect=optimize), \
             patch.object(app, "launch_flash_browser", side_effect=launch):
            message = app.launch_flash_browser_optimized("fsr")
        self.assertEqual(operations, ["network", ("launch", "fsr")])
        self.assertIn("network optimized", message)
        self.assertIn("browser started", message)

    def test_browser_auto_pipeline_continues_when_network_tuning_is_unavailable(self):
        with patch.object(app, "apply_network_optimizations", side_effect=RuntimeError("PolicyKit unavailable")), \
             patch.object(app, "launch_flash_browser", return_value="browser started") as launch:
            message = app.launch_flash_browser_optimized()
        launch.assert_called_once_with(upscaler_filter=None)
        self.assertIn("PolicyKit unavailable", message)
        self.assertIn("browser started", message)

    def test_optional_gamemode_and_gamescope_require_explicit_installer_flags(self):
        installer = (Path(__file__).resolve().parents[1] / "install-flash-geforce-now-kali.sh").read_text(encoding="utf-8")
        self.assertIn("--with-gamemode", installer)
        self.assertIn("--with-upscaling", installer)
        self.assertIn('if [ "$INSTALL_GAMEMODE" -eq 1 ]', installer)
        self.assertIn('if [ "$INSTALL_UPSCALING" -eq 1 ]', installer)
        self.assertIn("Gamescope is disabled for this launch", (Path(__file__).resolve().parents[1] / "flash-geforcenow-kali.py").read_text(encoding="utf-8"))


class GamescopeUpscalingTests(unittest.TestCase):
    def test_parses_active_xrandr_resolution(self):
        output = "Screen 0: minimum 320 x 200, current 1920 x 1080, maximum 16384 x 16384"
        self.assertEqual(app.parse_display_resolution(output), (1920, 1080))

    def test_parses_active_wlr_randr_mode(self):
        output = 'DP-1 "Display"\n  Enabled: yes\n  Modes:\n    2560x1440 px, 144.000 Hz (current)\n'
        self.assertEqual(app.parse_display_resolution(output), (2560, 1440))

    def test_parses_active_kscreen_doctor_mode(self):
        output = "Output: 1 DP-1 enabled connected\nModes: 1920x1080@60.00* 1280x720@60.00"
        self.assertEqual(app.parse_display_resolution(output), (1920, 1080))

    def test_kscreen_doctor_selects_the_starred_mode_when_multiple_modes_share_a_line(self):
        output = "Output: 1 DP-1 enabled connected\\nModes: 1280x720@60.00 1920x1080@60.00* 2560x1440@60.00"
        self.assertEqual(app.parse_display_resolution(output), (1920, 1080))

    def test_dynamic_render_resolution_preserves_aspect_ratio_at_two_thirds_scale(self):
        self.assertEqual(app.choose_upscale_render_resolution(1920, 1080), (1280, 720))
        self.assertEqual(app.choose_upscale_render_resolution(2560, 1440), (1704, 960))
        self.assertEqual(app.choose_upscale_render_resolution(3840, 2160), (2560, 1440))

    def test_rejects_small_or_invalid_display_resolutions(self):
        with self.assertRaisesRegex(ValueError, "outside the supported"):
            app.choose_upscale_render_resolution(320, 200)

    def test_gamescope_prefix_uses_nested_output_sizes_and_selected_upscaler(self):
        with patch.object(app.shutil, "which", return_value="/usr/bin/gamescope"):
            command = app.gamescope_upscale_prefix("nis", (1920, 1080))
        self.assertEqual(command[0], "/usr/bin/gamescope")
        self.assertEqual(command[1:9], ["-w", "1280", "-h", "720", "-W", "1920", "-H", "1080"])
        self.assertEqual(command[9:], ["-F", "nis", "-f"])

    def test_gamescope_prefix_requires_the_gamescope_executable(self):
        with patch.object(app.shutil, "which", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "sudo apt install gamescope"):
                app.gamescope_upscale_prefix("fsr", (1920, 1080))

    def test_gamescope_upscaled_browser_uses_an_isolated_profile_and_keeps_native_launch_untouched(self):
        with tempfile.TemporaryDirectory() as temp:
            profile = Path(temp) / "flash-profile"
            def which(name):
                return {
                    "chromium": "/usr/bin/chromium",
                    "gamescope": "/usr/bin/gamescope",
                }.get(name)
            with patch.object(app, "BROWSER_PROFILE_DIR", profile), \
                 patch.object(app, "detect_display_resolution", return_value=(1920, 1080)), \
                 patch.object(app.shutil, "which", side_effect=which), \
                 patch.object(app.subprocess, "Popen") as popen:
                message = app.launch_flash_browser(upscaler_filter="fsr")
            args = popen.call_args.args[0]
            self.assertEqual(args[0], "/usr/bin/gamescope")
            self.assertIn("-F", args)
            self.assertIn("fsr", args)
            self.assertIn("--", args)
            chromium_index = args.index("/usr/bin/chromium")
            self.assertIn("--app=" + app.WEB_CLIENT_URL, args[chromium_index:])
            self.assertIn("--enable-gamepad", args[chromium_index:])
            profile_arg = next(item for item in args if item.startswith("--user-data-dir="))
            self.assertIn("upscaled-fsr", profile_arg)
            self.assertIn("1280x720", message)
            self.assertIn("1920x1080", message)
            self.assertIn("spatial GPU upscaling", message)

    def test_native_flatpak_can_launch_inside_gamescope_nis_with_input_access(self):
        with patch.object(app, "flatpak_installed", return_value=True), \
             patch.object(app.shutil, "which", side_effect=lambda name: {
                 "gamescope": "/usr/bin/gamescope",
                 "flatpak": "/usr/bin/flatpak",
             }.get(name)), \
             patch.object(app, "run_command", return_value=type("R", (), {
                 "returncode": 0, "stdout": "Flatpak 1.16.2", "stderr": ""
             })()), \
             patch.object(app, "detect_display_resolution", return_value=(2560, 1440)), \
             patch.object(app, "open_native_client_log", return_value=(Path("/tmp/native-client.log"), __import__("io").BytesIO())), \
             patch.object(app.subprocess, "Popen") as popen:
            message = app.launch_native(upscaler_filter="nis")
        args = popen.call_args.args[0]
        self.assertEqual(args[0], "/usr/bin/gamescope")
        self.assertIn("-F", args)
        self.assertIn("nis", args)
        self.assertIn(
            ["/usr/bin/flatpak", "run", "--device=input", app.APP_ID],
            [args[i:i+4] for i in range(len(args) - 3)],
        )
        self.assertIn("NIS upscaling", message)

    def test_native_default_launch_never_invokes_gamescope(self):
        with patch.object(app, "flatpak_installed", return_value=True), \
             patch.object(app.shutil, "which", side_effect=lambda name: "/usr/bin/flatpak" if name == "flatpak" else None), \
             patch.object(app, "run_command", return_value=type("R", (), {
                 "returncode": 0, "stdout": "Flatpak 1.16.2", "stderr": ""
             })()), \
             patch.object(app, "gamescope_upscale_prefix") as gamescope, \
             patch.object(app, "open_native_client_log", return_value=(Path("/tmp/native-client.log"), __import__("io").BytesIO())) as log_open, \
             patch.object(app.subprocess, "Popen") as popen:
            message = app.launch_native()
        gamescope.assert_not_called()
        self.assertIn("directly", message)
        log_open.assert_called_once()
        self.assertEqual(popen.call_args.kwargs["stderr"], app.subprocess.STDOUT)


    def test_native_flatpak_direct_launch_passes_input_access(self):
        with patch.object(app, "flatpak_installed", return_value=True), \
             patch.object(app.shutil, "which", side_effect=lambda name: "/usr/bin/flatpak" if name == "flatpak" else None), \
             patch.object(app, "run_command", return_value=type("R", (), {
                 "returncode": 0, "stdout": "Flatpak 1.16.2", "stderr": ""
             })()), \
             patch.object(app, "open_native_client_log", return_value=(Path("/tmp/native-client.log"), __import__("io").BytesIO())), \
             patch.object(app.subprocess, "Popen") as popen:
            app.launch_native()
        self.assertEqual(
            popen.call_args.args[0],
            ["/usr/bin/flatpak", "run", "--device=input", app.APP_ID],
        )


class AutomaticNativeLaunchTests(unittest.TestCase):
    def test_browser_cli_uses_automatic_network_and_performance_pipeline(self):
        with patch.object(app, "launch_flash_browser_optimized", return_value="browser pipeline") as launch, \
             patch("builtins.print"):
            result = app.main(["--browser"])
        self.assertEqual(result, 0)
        launch.assert_called_once_with()

    def test_native_auto_launch_optimizes_network_then_uses_direct_native_client_by_default(self):
        operations = []

        def optimize_network():
            operations.append("network")
            return "network optimized"

        def launch_native(upscaler_filter=None):
            operations.append(("launch", upscaler_filter))
            return "native client started"

        with patch.object(app, "apply_network_optimizations", side_effect=optimize_network), \
             patch.object(app, "launch_native", side_effect=launch_native):
            message = app.launch_native_optimized()

        self.assertEqual(operations, ["network", ("launch", None)])
        self.assertIn("network optimized", message)
        self.assertIn("native client started", message)

    def test_native_auto_launch_still_starts_when_network_optimization_fails(self):
        with patch.object(app, "apply_network_optimizations", side_effect=RuntimeError("PolicyKit unavailable")), \
             patch.object(app, "launch_native", return_value="native client started") as launch:
            message = app.launch_native_optimized()

        launch.assert_called_once_with()
        self.assertIn("PolicyKit unavailable", message)
        self.assertIn("native client started", message)

    def test_native_auto_launch_falls_back_to_direct_client_when_fsr_is_unavailable(self):
        calls = []

        def launch_native(upscaler_filter=None):
            calls.append(upscaler_filter)
            if upscaler_filter == "fsr":
                raise RuntimeError("Gamescope is unavailable")
            return "native client started without Gamescope"

        with patch.object(app, "apply_network_optimizations", return_value="network optimized"), \
             patch.object(app, "launch_native", side_effect=launch_native):
            message = app.launch_native_optimized("fsr")

        self.assertEqual(calls, ["fsr", None])
        self.assertIn("Gamescope is unavailable", message)
        self.assertIn("native client started without Gamescope", message)

    def test_builtin_gui_browser_button_runs_the_automatic_pipeline_in_background(self):
        instance = object.__new__(app.FlashApp)
        with patch.object(app.FlashApp, "_background") as background:
            app.FlashApp._open_flash_browser(instance)
        self.assertEqual(background.call_count, 1)
        self.assertIs(background.call_args.args[0], app.launch_flash_browser_optimized)
        self.assertEqual(background.call_args.args[1], "GeForce NOW browser · Auto network + GameMode")

    def test_builtin_gui_upscaled_browser_button_runs_automatic_pipeline_in_background(self):
        instance = object.__new__(app.FlashApp)
        with patch.object(app.FlashApp, "_background") as background:
            app.FlashApp._open_flash_browser(instance, upscaler_filter="fsr")
        self.assertEqual(background.call_count, 1)
        callback, label = background.call_args.args
        self.assertIn("FSR", label)
        with patch.object(app, "launch_flash_browser_optimized", return_value="browser fsr"):
            callback()
        self.assertEqual(label, "GeForce NOW browser · FSR + Auto network + GameMode")

    def test_builtin_gui_native_button_runs_the_automatic_pipeline_in_background(self):
        instance = object.__new__(app.FlashApp)
        with patch.object(app.FlashApp, "_background") as background:
            app.FlashApp._launch_native(instance)

        background.assert_called_once_with(
            app.launch_native_optimized,
            "GeForce NOW automatic network tuning + direct native launch",
        )

    def test_launch_cli_uses_the_same_automatic_native_pipeline(self):
        with patch.object(app, "launch_native_optimized", return_value="automatic pipeline") as launch, \
             patch("builtins.print") as output:
            result = app.main(["--launch"])

        self.assertEqual(result, 0)
        launch.assert_called_once_with()
        output.assert_called_once_with("automatic pipeline")

    def test_upscaled_native_cli_uses_automatic_network_pipeline_and_selected_upscaler(self):
        with patch.object(app, "launch_native_optimized", return_value="automatic pipeline") as launch, \
             patch("builtins.print"):
            result = app.main(["--upscaled-native", "--upscaler", "nis"])

        self.assertEqual(result, 0)
        launch.assert_called_once_with("nis")

    def test_remove_native_integration_cli_restores_original_entry(self):
        with patch.object(app, "remove_native_desktop_integration", return_value="restored") as remove, \
             patch("builtins.print") as output:
            result = app.main(["--remove-native-integration"])

        self.assertEqual(result, 0)
        remove.assert_called_once_with()
        output.assert_called_once_with("restored")

    def test_native_integration_status_cli_reports_state(self):
        with patch.object(app, "native_desktop_integration_status", return_value="active") as status, \
             patch("builtins.print") as output:
            result = app.main(["--native-integration-status"])

        self.assertEqual(result, 0)
        status.assert_called_once_with()
        output.assert_called_once_with("active")


class NativeKernelGamepadLauncherContractTests(unittest.TestCase):
    def test_launcher_recognizes_native_and_uhid_routes(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "flash-geforcenow-kali.py").read_text(encoding="utf-8")
        for marker in (
            "flash_gfn_gamepad",
            "flash_kernel_gamepad_loaded",
            "FLASH Steam Input Compatible Xbox 360 Gamepad",
            "FLASH GeForce NOW HID Controller",
            "FLASH_GFN_GAMEPAD_REF",
        ):
            self.assertIn(marker, source)


if __name__ == "__main__":
    unittest.main()
