from __future__ import annotations

import hashlib
import importlib.util
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "flash-elliot-desktop-widgets.sh"
DATA_PROGRAM = ROOT / "flash-elliot-widget-data.py"
PANEL_CONFIGS = {
    "system": ROOT / "flash-elliot-widgets.conkyrc",
    "network": ROOT / "flash-elliot-widgets-network.conkyrc",
    "processes": ROOT / "flash-elliot-widgets-processes.conkyrc",
    "hardware": ROOT / "flash-elliot-widgets-hardware.conkyrc",
    "storage": ROOT / "flash-elliot-widgets-storage.conkyrc",
    "market": ROOT / "flash-elliot-widgets-market.conkyrc",
}

spec = importlib.util.spec_from_file_location("flash_elliot_widget_data", DATA_PROGRAM)
assert spec and spec.loader
widget_data = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = widget_data
spec.loader.exec_module(widget_data)


class FlashElliotDesktopWidgetTests(unittest.TestCase):
    def test_installer_has_valid_bash_syntax_and_help(self):
        syntax = subprocess.run(["bash", "-n", str(INSTALLER)], capture_output=True, text=True)
        self.assertEqual(syntax.returncode, 0, syntax.stderr)
        help_result = subprocess.run(["bash", str(INSTALLER), "help"], capture_output=True, text=True)
        self.assertEqual(help_result.returncode, 0, help_result.stderr)
        for required in ("install", "status", "restart", "uninstall", "--purge", "not with sudo",
                         "six", "multi-panel", "per-user"):
            self.assertIn(required, help_result.stdout.lower())

    def test_python_collector_compiles_and_exposes_all_live_sections(self):
        result = subprocess.run([sys.executable, "-m", "py_compile", str(DATA_PROGRAM)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        help_result = subprocess.run([sys.executable, str(DATA_PROGRAM), "--help"], capture_output=True, text=True)
        self.assertEqual(help_result.returncode, 0, help_result.stderr)
        for command in ("telemetry", "cores", "network", "connections", "processes",
                        "hardware", "security", "storage", "crypto"):
            self.assertIn(command, help_result.stdout)

    def test_installer_pins_match_every_downloaded_asset_hash(self):
        installer = INSTALLER.read_text(encoding="utf-8")
        pinned = re.findall(r"^([A-Z0-9_]+_SHA256)='([0-9a-f]{64})'$", installer, re.MULTILINE)
        pin_map = dict(pinned)
        self.assertIn("DATA_SHA256", pin_map)
        self.assertEqual(hashlib.sha256(DATA_PROGRAM.read_bytes()).hexdigest(), pin_map["DATA_SHA256"])
        for name, path in PANEL_CONFIGS.items():
            key = "PANEL_" + name.upper() + "_SHA256"
            self.assertIn(key, pin_map, f"Missing checksum pin: {key}")
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), pin_map[key], f"Stale pin for {name}")

    def test_default_route_chooses_lowest_metric_non_loopback_route(self):
        routes = """Iface Destination Gateway Flags RefCnt Use Metric Mask
eth0 00000000 0100000A 0003 0 0 100 00000000
wlan0 00000000 0100000A 0003 0 0 20 00000000
lo 00000000 00000000 0001 0 0 1 00000000
"""
        self.assertEqual(widget_data.default_interface(routes), "wlan0")

    def test_cpu_usage_is_bounded_and_requires_a_previous_sample(self):
        self.assertIsNone(widget_data.cpu_usage(None, (100, 40)))
        self.assertAlmostEqual(widget_data.cpu_usage({"total": 100, "idle": 40}, (200, 90)), 50.0)
        self.assertIsNone(widget_data.cpu_usage({"total": 100, "idle": 40}, (90, 50)))

    def test_per_core_parser_and_usage_ignore_aggregate_cpu_line(self):
        sample = "cpu  100 0 50 850 0 0 0 0\ncpu0 60 0 20 420 0 0 0 0\ncpu1 40 0 30 430 0 0 0 0\n"
        parsed = widget_data.parse_cpu_core_counters(sample)
        self.assertEqual(set(parsed), {"cpu0", "cpu1"})
        self.assertEqual(parsed["cpu0"], (500, 420))
        usage = widget_data.cpu_core_usage({"cpu0": {"total": 450, "idle": 400}}, parsed)
        self.assertAlmostEqual(usage["cpu0"], 60.0)
        self.assertIsNone(usage["cpu1"])

    def test_proc_stat_parser_handles_spaces_and_parentheses_in_command_names(self):
        row = "123 (browser helper (GPU)) S 1 2 3 4 5 6 7 8 9 10 110 20 0 0 20 0 3 0 0 4096 256 0"
        parsed = widget_data.parse_proc_stat_line(row)
        self.assertEqual(parsed["pid"], 123)
        self.assertEqual(parsed["name"], "browser helper (GPU)")
        self.assertEqual(parsed["ticks"], 130)

    def test_tcp_socket_parser_counts_states_and_extracts_listening_ports(self):
        table = """sl local_address rem_address st tx_queue rx_queue tr tm->when retrnsmt uid timeout inode
0: 00000000:1F90 00000000:0000 0A 00000000:00000000 00:00000000 00000000 1000 0 1
1: 0100007F:0050 00000000:0000 0A 00000000:00000000 00:00000000 00000000 1000 0 2
2: 0100007F:C001 0100007F:0050 01 00000000:00000000 00:00000000 00000000 1000 0 3
3: 0100007F:C002 0100007F:0050 06 00000000:00000000 00:00000000 00000000 1000 0 4
"""
        parsed = widget_data.parse_socket_table(table)
        self.assertEqual(parsed["LISTEN"], 2)
        self.assertEqual(parsed["ESTABLISHED"], 1)
        self.assertEqual(parsed["TIME_WAIT"], 1)
        self.assertEqual(parsed["listening_ports"], [80, 8080])

    def test_pressure_parser_reads_avg10_without_guessing_missing_metrics(self):
        source = "some avg10=1.25 avg60=2.50 avg300=3.75 total=100\nfull avg10=0.25 avg60=0.50 avg300=0.75 total=20\n"
        self.assertEqual(widget_data.parse_pressure_text(source), {"some": 1.25, "full": 0.25})
        self.assertEqual(widget_data.parse_pressure_text(""), {})

    def test_crypto_output_maps_coin_ids_to_tickers_and_24h_change(self):
        payload = {
            "bitcoin": {"usd": 42000.5, "usd_24h_change": 1.25},
            "ethereum": {"usd": 2200.0, "usd_24h_change": -0.5},
            "solana": {"usd": 100.0, "usd_24h_change": 0.0},
        }
        lines = widget_data.format_crypto_payload(payload, ["bitcoin", "ethereum", "solana"], "usd")
        joined = "\n".join(lines)
        for expected in ("BTC", "ETH", "SOL", "$42,000.50", "+1.25%", "-0.50%", "+0.00%"):
            self.assertIn(expected, joined)

    def test_crypto_config_is_bounded_and_can_disable_the_market_panel(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            config_dir = root / "config" / "flash-elliot-widgets"
            config_dir.mkdir(parents=True)
            (config_dir / "config.json").write_text(
                '{"currency":"EUR","coins":[],"refresh_seconds":1}', encoding="utf-8"
            )
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(root / "config")}):
                coins, currency, refresh = widget_data.load_crypto_config()
            self.assertEqual(coins, [])
            self.assertEqual(currency, "eur")
            self.assertEqual(refresh, 60)

    def test_crypto_market_requests_are_cached_for_the_configured_interval(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            config_dir = root / "config" / "flash-elliot-widgets"
            config_dir.mkdir(parents=True)
            (config_dir / "config.json").write_text(
                '{"currency":"usd","coins":["bitcoin"],"refresh_seconds":300}', encoding="utf-8"
            )
            payload = {"bitcoin": {"usd": 50000, "usd_24h_change": 2.0}}
            with mock.patch.dict(os.environ, {
                "XDG_CONFIG_HOME": str(root / "config"),
                "XDG_CACHE_HOME": str(root / "cache"),
            }), mock.patch.object(widget_data, "fetch_crypto_prices", return_value=payload) as fetch, \
                 mock.patch.object(widget_data.time, "time", return_value=1000.0):
                first = widget_data.collect_crypto()
                second = widget_data.collect_crypto()
            self.assertIn("BTC", first)
            self.assertIn("BTC", second)
            fetch.assert_called_once_with(["bitcoin"], "usd")

    def test_each_panel_is_a_separate_compact_conky_window(self):
        expected = {
            "system": ("top_left", "telemetry", "cores"),
            "network": ("top_right", "network", "connections"),
            "processes": ("middle_left", "processes"),
            "hardware": ("middle_right", "hardware", "security"),
            "storage": ("bottom_left", "storage"),
            "market": ("bottom_right", "crypto"),
        }
        for name, markers in expected.items():
            path = PANEL_CONFIGS[name]
            self.assertTrue(path.is_file(), f"Missing {name} panel config")
            source = path.read_text(encoding="utf-8")
            self.assertIn("own_window=true", source)
            self.assertIn("own_window_type='desktop'", source)
            self.assertIn("FlashElliot" + name.title(), source)
            self.assertIn("execi", source)
            for marker in markers:
                self.assertIn(marker, source)

    def test_installer_manages_six_independent_panel_processes(self):
        source = INSTALLER.read_text(encoding="utf-8")
        for marker in (
            "PANEL_IDS=(system network processes hardware storage market)",
            "start_panel",
            "stop_panel",
            "panel_pids",
            "PANEL_CONFIG_DIR",
            "Six separate",
            "multi-panel",
        ):
            self.assertIn(marker, source)

    def test_collector_is_read_only_and_does_not_change_network_policy(self):
        source = DATA_PROGRAM.read_text(encoding="utf-8").lower()
        for forbidden in ("tcpdump", "scapy", "iptables -f", "nft flush", "ip link set", "ethtool -s"):
            self.assertNotIn(forbidden, source)
        self.assertIn("/proc/net/route", source)
        self.assertIn("rx_bytes", source)
        self.assertIn("tx_bytes", source)
        for function in ("collect_processes", "collect_connections", "collect_security", "collect_storage"):
            self.assertIn(function, source)


if __name__ == "__main__":
    unittest.main()
