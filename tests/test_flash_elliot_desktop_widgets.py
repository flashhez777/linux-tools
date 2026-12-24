from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "flash-elliot-desktop-widgets.sh"
DATA_PROGRAM = ROOT / "flash-elliot-widget-data.py"
CONKY_CONFIG = ROOT / "flash-elliot-widgets.conkyrc"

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
        for required in ("install", "status", "restart", "uninstall", "--purge", "not with sudo"):
            self.assertIn(required, help_result.stdout.lower())

    def test_python_collector_compiles_and_exposes_three_data_sections(self):
        result = subprocess.run([sys.executable, "-m", "py_compile", str(DATA_PROGRAM)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        help_result = subprocess.run([sys.executable, str(DATA_PROGRAM), "--help"], capture_output=True, text=True)
        self.assertEqual(help_result.returncode, 0, help_result.stderr)
        for command in ("telemetry", "network", "crypto"):
            self.assertIn(command, help_result.stdout)


    def test_installer_pins_match_the_downloaded_asset_hashes(self):
        installer = INSTALLER.read_text(encoding="utf-8")
        for name, asset in (("DATA_SHA256", DATA_PROGRAM), ("CONKY_SHA256", CONKY_CONFIG)):
            import re
            match = re.search(rf"^{name}='([0-9a-f]{{64}})'$", installer, re.MULTILINE)
            self.assertIsNotNone(match, f"Missing SHA-256 pin for {name}")
            import hashlib
            digest = hashlib.sha256(asset.read_bytes()).hexdigest()
            self.assertEqual(match.group(1), digest, f"Stale SHA-256 pin for {asset.name}")

    def test_default_route_chooses_lowest_metric_non_loopback_route(self):
        routes = """Iface Destination Gateway Flags RefCnt Use Metric Mask\neth0 00000000 0100000A 0003 0 0 100 00000000\nwlan0 00000000 0100000A 0003 0 0 20 00000000\nlo 00000000 00000000 0001 0 0 1 00000000\n"""
        self.assertEqual(widget_data.default_interface(routes), "wlan0")

    def test_cpu_usage_is_bounded_and_requires_a_previous_sample(self):
        self.assertIsNone(widget_data.cpu_usage(None, (100, 40)))
        self.assertAlmostEqual(widget_data.cpu_usage({"total": 100, "idle": 40}, (200, 90)), 50.0)
        self.assertIsNone(widget_data.cpu_usage({"total": 100, "idle": 40}, (90, 50)))

    def test_rates_and_memory_are_formatted_without_negative_deltas(self):
        self.assertAlmostEqual(widget_data.bytes_per_second(100, 300, 2.0), 100.0)
        self.assertIsNone(widget_data.bytes_per_second(300, 100, 1.0))
        self.assertEqual(widget_data.format_rate(1024), "1 KiB/s")
        parsed = widget_data.parse_meminfo("MemTotal: 1024 kB\nMemAvailable: 256 kB\nSwapTotal: 0 kB\n")
        self.assertEqual(parsed["MemTotal"], 1024 * 1024)
        self.assertEqual(parsed["MemAvailable"], 256 * 1024)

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
            config_path = config_dir / "config.json"
            config_path.write_text('{"currency":"EUR","coins":[],"refresh_seconds":1}', encoding="utf-8")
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

    def test_conky_config_has_styled_system_network_and_market_panels(self):
        source = CONKY_CONFIG.read_text(encoding="utf-8")
        for text in (
            "own_window_type = 'desktop'",
            "F L A S H  //  E L L I O T",
            "SYSTEM & PERFORMANCE",
            "NETWORK STATUS",
            "CRYPTO MARKET",
            "flash-elliot-widget-data.py\" telemetry",
            "flash-elliot-widget-data.py\" network",
            "flash-elliot-widget-data.py\" crypto",
        ):
            self.assertIn(text, source)

    def test_collector_is_read_only_and_does_not_invoke_packet_capture_tools(self):
        source = DATA_PROGRAM.read_text(encoding="utf-8").lower()
        for forbidden in ("tcpdump", "scapy", "iptables -f", "nft flush", "ip link set", "ethtool -s"):
            self.assertNotIn(forbidden, source)
        self.assertIn("/proc/net/route", source)
        self.assertIn("rx_bytes", source)
        self.assertIn("tx_bytes", source)


if __name__ == "__main__":
    unittest.main()
