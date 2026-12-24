#!/usr/bin/env python3
"""Regression tests for the FLASH autonomous network QoS scheduler."""

import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash-qos-scheduler.py"
SPEC = importlib.util.spec_from_file_location("flash_qos_scheduler", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


class FlashQosSchedulerTests(unittest.TestCase):
    def test_selects_default_route_with_lowest_metric(self):
        routes = [
            {"dst": "default", "dev": "wlan0", "metric": 600},
            {"dst": "default", "dev": "eth0", "metric": 100},
            {"dst": "10.0.0.0/24", "dev": "docker0", "metric": 1},
        ]
        self.assertEqual(MODULE.detect_default_interface(routes), "eth0")

    def test_rejects_missing_or_unsafe_default_route_interface(self):
        self.assertIsNone(MODULE.detect_default_interface([]))
        self.assertIsNone(MODULE.detect_default_interface([{"dst": "default"}]))
        self.assertIsNone(MODULE.detect_default_interface([
            {"dst": "default", "dev": "eth0;touch /tmp/pwned"}
        ]))

    def test_offline_policy_classifies_idle_balanced_bulk_and_latency_pressure(self):
        engine = MODULE.QoSPolicyEngine()
        self.assertEqual(engine.decide(0, 0, None, 0).mode, "idle")
        self.assertEqual(engine.decide(400_000, 500_000, 25, 0).mode, "balanced")
        self.assertEqual(engine.decide(2_000_000, 3_000_000, 25, 0).mode, "bulk")
        self.assertEqual(engine.decide(400_000, 500_000, 120, 0).mode, "interactive")
        self.assertEqual(engine.decide(0, 0, None, 300_000).mode, "interactive")

    def test_decisions_include_explainable_reasons_and_bounded_confidence(self):
        decision = MODULE.QoSPolicyEngine().decide(400_000, 500_000, 120, 0)
        self.assertTrue(decision.reasons)
        self.assertGreaterEqual(decision.confidence, 0.0)
        self.assertLessEqual(decision.confidence, 1.0)

    def test_hysteresis_requires_two_matching_samples_before_switching(self):
        state = MODULE.ModeHysteresis(initial_mode="idle", confirmations=2)
        self.assertEqual(state.update("bulk"), "idle")
        self.assertEqual(state.update("bulk"), "bulk")
        self.assertEqual(state.update("idle"), "bulk")
        self.assertEqual(state.update("idle"), "idle")

    def test_cake_command_uses_only_validated_interface_mode_and_rate(self):
        command = MODULE.build_egress_cake_command("eth0", "interactive", 25_000)
        self.assertEqual(command[:5], ["tc", "qdisc", "replace", "dev", "eth0"])
        self.assertIn("cake", command)
        self.assertIn("25000kbit", command)
        self.assertIn("diffserv4", command)
        self.assertIn("dual-srchost", command)
        self.assertIn("ack-filter", command)
        self.assertIn("handle", command)
        self.assertIn(MODULE.QDISC_HANDLE, command)

    def test_root_qdisc_identity_parser_recognizes_only_the_flash_handle(self):
        self.assertEqual(MODULE.parse_root_qdisc_details("qdisc cake 7e57: root refcnt 2\n"), ("cake", "7e57:"))
        self.assertEqual(MODULE.parse_root_qdisc_details("qdisc cake 1: root refcnt 2\n"), ("cake", "1:"))
        self.assertIsNone(MODULE.parse_root_qdisc_details("qdisc fq_codel 0: parent 1:1\n"))

    def test_unlimited_cake_command_does_not_invent_a_bandwidth_limit(self):
        command = MODULE.build_egress_cake_command("wlan0", "bulk", None)
        self.assertNotIn("bandwidth", command)
        self.assertIn("besteffort", command)

    def test_ifb_download_command_uses_destination_host_fairness(self):
        command = MODULE.build_ifb_cake_command("flashqos0", 80_000, "balanced")
        self.assertIn("80000kbit", command)
        self.assertIn("dual-dsthost", command)
        self.assertIn("ingress", command)
        self.assertNotIn("ack-filter", command)

    def test_ifb_supports_native_autorate_ingress_without_a_fixed_download_cap(self):
        command = MODULE.build_ifb_cake_command("flashqos0", None, "interactive")
        self.assertIn("autorate-ingress", command)
        self.assertIn("ingress", command)
        self.assertNotIn("bandwidth", command)
        self.assertIn("dual-dsthost", command)

    def test_commands_reject_shell_metacharacters_unknown_modes_and_invalid_rates(self):
        for iface in ("eth0;id", "../eth0", "", "a" * 17):
            with self.subTest(iface=iface), self.assertRaises(ValueError):
                MODULE.build_egress_cake_command(iface, "idle", None)
        with self.assertRaises(ValueError):
            MODULE.build_egress_cake_command("eth0", "execute", None)
        for rate in (0, -1, 10_000_000_000):
            with self.subTest(rate=rate), self.assertRaises(ValueError):
                MODULE.build_egress_cake_command("eth0", "idle", rate)

    def test_download_shaping_is_disabled_without_an_explicit_rate(self):
        config = MODULE.QoSConfig.from_env({})
        self.assertFalse(config.enable_download)
        self.assertIsNone(config.download_kbit)

    def test_environment_file_parser_reads_only_allowlisted_non_executable_values(self):
        parsed = MODULE.parse_environment_file(
            "# ignored comment\n"
            "FLASH_QOS_UPLOAD_KBIT=12000\n"
            "FLASH_QOS_ENABLE_DOWNLOAD='1'\n"
            "UNRELATED_COMMAND=touch /tmp/should-not-exist\n"
        )
        self.assertEqual(parsed, {
            "FLASH_QOS_UPLOAD_KBIT": "12000",
            "FLASH_QOS_ENABLE_DOWNLOAD": "1",
        })
        with self.assertRaises(ValueError):
            MODULE.parse_environment_file('FLASH_QOS_PROBE_HOST="unterminated\n')

    def test_environment_configuration_is_bounded_and_download_requires_a_rate(self):
        config = MODULE.QoSConfig.from_env({
            "FLASH_QOS_UPLOAD_KBIT": "25000",
            "FLASH_QOS_DOWNLOAD_KBIT": "80000",
            "FLASH_QOS_ENABLE_DOWNLOAD": "1",
            "FLASH_QOS_POLL_INTERVAL": "5",
        })
        self.assertEqual(config.upload_kbit, 25_000)
        self.assertEqual(config.download_kbit, 80_000)
        self.assertTrue(config.enable_download)
        with self.assertRaises(ValueError):
            MODULE.QoSConfig.from_env({"FLASH_QOS_POLL_INTERVAL": "0"})
        automatic = MODULE.QoSConfig.from_env({"FLASH_QOS_ENABLE_DOWNLOAD": "1"})
        self.assertTrue(automatic.enable_download)
        self.assertIsNone(automatic.download_kbit)

    def test_counters_parse_proc_net_dev_interface_row(self):
        row = "  eth0: 1000 2 3 4 5 6 7 8 2000 9 10 11 12 13 14 15"
        self.assertEqual(MODULE.parse_interface_counters(row), (1000, 2000))
        self.assertIsNone(MODULE.parse_interface_counters(" malformed row "))

    def test_installer_and_unit_are_present_and_service_is_privileged_but_hardened(self):
        installer = (ROOT / "install-flash-qos-scheduler.sh").read_text(encoding="utf-8")
        unit = (ROOT / "systemd" / "flash-qos-scheduler.service").read_text(encoding="utf-8")
        self.assertIn("FLASH_QOS_SCHEDULER_INSTALLER_V1", installer)
        self.assertIn("FLASH_QOS_SCHEDULER_SERVICE_V1", unit)
        self.assertIn("CAP_NET_ADMIN", unit)
        self.assertIn("NoNewPrivileges=true", unit)
        self.assertIn("ProtectSystem=strict", unit)

    def test_local_policy_engine_has_no_external_llm_runtime_or_api_dependency(self):
        source = SCRIPT.read_text(encoding="utf-8").lower()
        self.assertNotIn("ollama", source)
        self.assertNotIn("openai", source)
        self.assertNotIn("requests", source)
        self.assertNotIn("urllib.request", source)


    def test_installer_persists_only_available_optional_modules_and_uninstaller_removes_owned_file(self):
        installer = (ROOT / "install-flash-qos-scheduler.sh").read_text(encoding="utf-8")
        uninstaller = (ROOT / "flash-qos-scheduler-uninstall.sh").read_text(encoding="utf-8")
        self.assertIn("FLASH_QOS_MODULES_LOAD_V1", installer)
        self.assertIn("FLASH_QOS_ENABLE_DOWNLOAD=1", installer)
        self.assertIn("FLASH_QOS_DOWNLOAD_KBIT=0", installer)
        self.assertIn("printf '%s\\n' \"${MODULES[@]}\"", installer)
        self.assertNotIn("printf '%s\\\\n' \"${MODULES[@]}\"", installer)
        self.assertIn("MODULES+=(\"sch_cake\")", installer)
        self.assertIn("MODULES+=(\"ifb\")", installer)
        self.assertIn("FLASH_QOS_MODULES_LOAD_V1", uninstaller)
        self.assertIn("rm -f -- \"$MODULES_FILE\"", uninstaller)

    def test_root_lifecycle_scripts_verify_flash_executable_identity(self):
        installer = (ROOT / "install-flash-qos-scheduler.sh").read_text(encoding="utf-8")
        uninstaller = (ROOT / "flash-qos-scheduler-uninstall.sh").read_text(encoding="utf-8")
        self.assertIn('if [[ -L "$APP_PATH" ]]', installer)
        self.assertIn("FLASH_QOS_SCHEDULER_V1", installer)
        self.assertIn('if [[ -L "$APP_PATH" ]]', uninstaller)
        self.assertIn("FLASH_QOS_SCHEDULER_V1", uninstaller)
        self.assertLess(uninstaller.index('grep -Fq \'FLASH_QOS_SCHEDULER_V1\''), uninstaller.index('"$APP_PATH" restore'))

    def test_only_default_handle_noqueue_or_fq_codel_are_takeover_candidates(self):
        self.assertIn(("noqueue", "0:"), MODULE.SAFE_DEFAULT_QDISCS)
        self.assertIn(("fq_codel", "0:"), MODULE.SAFE_DEFAULT_QDISCS)
        self.assertNotIn(("fq_codel", "7e57:"), MODULE.SAFE_DEFAULT_QDISCS)

    def test_service_has_root_identity_but_only_network_capabilities(self):
        unit = (ROOT / "systemd" / "flash-qos-scheduler.service").read_text(encoding="utf-8")
        self.assertIn("User=root", unit)
        self.assertIn("CapabilityBoundingSet=CAP_NET_ADMIN CAP_NET_RAW", unit)
        self.assertIn("AmbientCapabilities=CAP_NET_ADMIN CAP_NET_RAW", unit)
        self.assertNotIn("CAP_SYS_ADMIN", unit)
        self.assertNotIn("CAP_SYS_MODULE", unit)
        self.assertIn("ProtectKernelModules=true", unit)
        self.assertIn("ProtectKernelTunables=true", unit)



    def test_restore_refuses_to_delete_state_when_owned_interface_is_missing(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            state_path = Path(temp_dir) / "state.json"
            state_path.write_text('{"marker": "FLASH_QOS_SCHEDULER_V1"}', encoding="utf-8")
            owned_state = {
                "marker": MODULE.SCRIPT_MARKER,
                "interface": None,
                "egress_owned": True,
                "download_owned": False,
                "egress_kind": "cake",
                "baseline_qdisc": "noqueue",
            }
            with mock.patch.object(MODULE, "STATE_FILE", state_path), \
                 mock.patch.object(MODULE, "_safe_state_read", return_value=owned_state):
                service = MODULE.QoSService(MODULE.QoSConfig.from_env({}))
                with self.assertRaises(RuntimeError):
                    service.restore()
                self.assertTrue(state_path.exists())

    def test_restore_keeps_egress_ownership_when_kernel_rejects_qdisc_deletion(self):
        service = MODULE.QoSService(MODULE.QoSConfig.from_env({}))
        service.interface = "eth0"
        service.egress_owned = True
        service.egress_kind = "cake"
        service.baseline_qdisc = "noqueue"
        failed = MODULE.subprocess.CompletedProcess(["tc"], 1, "", "permission denied")
        with mock.patch.object(MODULE, "is_flash_qdisc", return_value=True), \
             mock.patch.object(MODULE, "run_command", return_value=failed):
            with self.assertRaises(RuntimeError):
                service._restore_egress("eth0")
        self.assertTrue(service.egress_owned)

    def test_restore_keeps_download_ownership_when_kernel_rejects_filter_deletion(self):
        service = MODULE.QoSService(MODULE.QoSConfig.from_env({}))
        service.interface = "eth0"
        service.download_owned = True
        filter_state = MODULE.subprocess.CompletedProcess(
            ["tc"], 0, "filter protocol all pref 49152 u32 action mirred egress redirect dev flashqos0\n", ""
        )
        failed = MODULE.subprocess.CompletedProcess(["tc"], 1, "", "filter busy")
        with mock.patch.object(MODULE, "is_flash_qdisc", return_value=True), \
             mock.patch.object(MODULE, "run_command", side_effect=[filter_state, failed]):
            with self.assertRaises(RuntimeError):
                service._restore_download("eth0")
        self.assertTrue(service.download_owned)



    def test_download_setup_preserves_ifb_when_ingress_filters_cannot_be_verified(self):
        service = MODULE.QoSService(MODULE.QoSConfig.from_env({
            "FLASH_QOS_ENABLE_DOWNLOAD": "1",
        }))
        query_results = [
            MODULE.subprocess.CompletedProcess(["ip"], 1, "", "not found"),
            MODULE.subprocess.CompletedProcess(["tc"], 0, "qdisc cake 7e57: root\\n", ""),
            MODULE.subprocess.CompletedProcess(["tc"], 2, "", "netlink unavailable"),
        ]
        issued = []

        def fake_run(command, timeout=8.0):
            issued.append(list(command))
            if command[:3] == ["tc", "filter", "add"]:
                raise RuntimeError("simulated filter setup failure")
            return MODULE.subprocess.CompletedProcess(list(command), 0, "", "")

        with mock.patch.object(MODULE, "run_command", side_effect=query_results), \
             mock.patch.object(service, "_run", side_effect=fake_run):
            service._setup_download("eth0")

        self.assertFalse(service.download_owned)
        self.assertFalse(any(command[:3] == ["ip", "link", "del"] for command in issued))



    def test_installer_checks_root_using_id_without_parameter_expansion(self):
        installer = (ROOT / "install-flash-qos-scheduler.sh").read_text(encoding="utf-8")
        self.assertIn('if [[ "$(id -u)" != "0" ]]; then', installer)
        self.assertIn('case " ${ID:-} ${ID_LIKE:-} " in', installer)
        self.assertIn('Detected: ${PRETTY_NAME:-unknown}.', installer)
        self.assertNotIn(r"\${", installer)



if __name__ == "__main__":
    unittest.main()
