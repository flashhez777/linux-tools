from __future__ import annotations

import hashlib
import importlib.util
import os
import re
import subprocess
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "flash-elliot-desktop-widgets.sh"
DATA_PROGRAM = ROOT / "flash-elliot-widget-data.py"
PACKET_MONITOR = ROOT / "flash-elliot-packet-monitor.py"
CHAT_PROGRAM = ROOT / "flash-elliot-mini-chat.py"
CHAT_BRIDGE = ROOT / "flash-elliot-chatgpt-bridge.mjs"
PANEL_CONFIGS = {
    "system": ROOT / "flash-elliot-widgets.conkyrc",
    "network": ROOT / "flash-elliot-widgets-network.conkyrc",
    "processes": ROOT / "flash-elliot-widgets-processes.conkyrc",
    "hardware": ROOT / "flash-elliot-widgets-hardware.conkyrc",
    "storage": ROOT / "flash-elliot-widgets-storage.conkyrc",
    "market": ROOT / "flash-elliot-widgets-market.conkyrc",
    "security": ROOT / "flash-elliot-widgets-security.conkyrc",
    "developer": ROOT / "flash-elliot-widgets-developer.conkyrc",
}

chat_spec = importlib.util.spec_from_file_location("flash_elliot_mini_chat", CHAT_PROGRAM)
assert chat_spec and chat_spec.loader
mini_chat = importlib.util.module_from_spec(chat_spec)
sys.modules[chat_spec.name] = mini_chat
chat_spec.loader.exec_module(mini_chat)

packet_spec = importlib.util.spec_from_file_location("flash_elliot_packet_monitor", PACKET_MONITOR)
assert packet_spec and packet_spec.loader
packet_monitor = importlib.util.module_from_spec(packet_spec)
sys.modules[packet_spec.name] = packet_monitor
packet_spec.loader.exec_module(packet_monitor)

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
                         "one compact panel", "packet", "mini-chat", "noncommercial"):
            self.assertIn(required, help_result.stdout.lower())

    def test_python_collector_compiles_and_exposes_all_live_sections(self):
        result = subprocess.run([sys.executable, "-m", "py_compile", str(DATA_PROGRAM)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        help_result = subprocess.run([sys.executable, str(DATA_PROGRAM), "--help"], capture_output=True, text=True)
        self.assertEqual(help_result.returncode, 0, help_result.stderr)
        for command in ("telemetry", "cores", "network", "connections", "processes",
                        "hardware", "security", "storage", "crypto", "capture", "developer", "events", "kernel", "cache", "serve"):
            self.assertIn(command, help_result.stdout)

    def test_installer_pins_match_every_downloaded_asset_hash(self):
        installer = INSTALLER.read_text(encoding="utf-8")
        pinned = re.findall(r"^([A-Z0-9_]+_SHA256)='([0-9a-f]{64})'$", installer, re.MULTILINE)
        pin_map = dict(pinned)
        self.assertIn("DATA_SHA256", pin_map)
        self.assertEqual(hashlib.sha256(DATA_PROGRAM.read_bytes()).hexdigest(), pin_map["DATA_SHA256"])
        self.assertIn("CHAT_SHA256", pin_map)
        self.assertEqual(hashlib.sha256(CHAT_PROGRAM.read_bytes()).hexdigest(), pin_map["CHAT_SHA256"])
        self.assertIn("CHAT_BRIDGE_SHA256", pin_map)
        self.assertEqual(hashlib.sha256(CHAT_BRIDGE.read_bytes()).hexdigest(), pin_map["CHAT_BRIDGE_SHA256"])
        key = "PANEL_SYSTEM_SHA256"
        self.assertIn(key, pin_map, f"Missing checksum pin: {key}")
        self.assertEqual(hashlib.sha256(PANEL_CONFIGS["system"].read_bytes()).hexdigest(), pin_map[key], "Stale system panel pin")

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

    def test_socket_owner_parser_maps_local_processes_to_peer_endpoints(self):
        sample = (
            "Netid State Recv-Q Send-Q Local Address:Port Peer Address:Port Process\n"
            'tcp ESTAB 0 0 192.0.2.10:51514 198.51.100.20:443 users:(("firefox",pid=1234,fd=77))\n'
            'tcp ESTAB 0 0 192.0.2.10:53000 203.0.113.8:443 users:(("python3",pid=5678,fd=4))\n'
            "udp UNCONN 0 0 127.0.0.1:5353 0.0.0.0:*\n"
        )
        rows = widget_data.parse_socket_owners(sample)
        self.assertEqual(len(rows), 2)
        self.assertIn("1234", rows[0])
        self.assertIn("firefox", rows[0])
        self.assertIn("198.51.100.20:443", rows[0])
        self.assertIn("python3", rows[1])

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

    def test_undercover_telemetry_does_not_expose_linux_hostname(self):
        source = DATA_PROGRAM.read_text(encoding="utf-8")
        self.assertIn('f"SYSTEM  UP  {uptime_label}"', source)
        self.assertNotIn("socket.gethostname()", source)

    def test_hud_is_one_compact_window_with_low_refresh_rates(self):
        source = PANEL_CONFIGS["system"].read_text(encoding="utf-8")
        self.assertIn("own_window=true", source)
        self.assertIn("own_window_type='desktop'", source)
        self.assertIn("update_interval=5.0", source)
        self.assertIn("cache compact", source)
        self.assertEqual(source.count("execi"), 1)
        self.assertNotIn("cache telemetry", source)
        self.assertNotIn("cache network", source)
        self.assertNotIn("cache processes", source)
        self.assertNotIn("cpugraph", source)
        self.assertNotIn("cache cores", source)
        self.assertIn("own_window_colour='F2F2F2'", source)
        self.assertIn("own_window_argb_value=248", source)
        self.assertIn("default_color='20252B'", source)
        self.assertIn("0078D7", source)
        self.assertIn("font='sans:size=10'", source)
        self.assertIn("Performance", source)
        self.assertIn("own_window_type='desktop'", source)
        self.assertNotIn("kali-undercover", source.lower())

    def test_installer_backs_up_custom_active_panel_before_activating_tuned_panel(self):
        source = INSTALLER.read_text(encoding="utf-8")
        self.assertIn("backup_active_system_panel \"$config\"", source)
        self.assertIn('backup="$config.pre-v3.1.bak"', source)
        self.assertIn('while [[ -e "$backup" || -L "$backup" ]]', source)
        self.assertIn('mv -- "$config" "$backup"', source)
        self.assertIn('install -m 0600 "$FLASH_WIDGETS_STAGE/system.conkyrc" "$config"', source)
        self.assertNotIn("Preserving customized system panel config", source)

    def test_old_panel_assets_are_not_active_in_the_compact_hud(self):
        source = INSTALLER.read_text(encoding="utf-8")
        self.assertIn("PANEL_IDS=(system)", source)
        self.assertIn("LEGACY_PANEL_IDS=(network processes hardware storage market security developer)", source)
        self.assertIn("cleanup_obsolete_panel_configs", source)
        self.assertIn(".disabled", source)

    def test_chatgpt_sdk_stage_path_is_initialized_safely_under_nounset(self):
        source = INSTALLER.read_text(encoding="utf-8")
        match = re.search(
            r'local stage="\$1" sdk_tmp node_major\n\s*sdk_tmp="\$stage/sdk-source"',
            source,
        )
        self.assertIsNotNone(match, "SDK setup must initialize stage before deriving sdk_tmp")
        self.assertNotIn('local stage="$1" sdk_tmp="$stage/sdk-source"', source)

        probe = (
            "probe() {\n"
            + match.group(0)
            + '\n  printf "%s" "$sdk_tmp"\n'
            + "}\n"
            + 'probe "$1"\n'
        )
        result = subprocess.run(
            ["bash", "-u", "-c", probe, "flash-test", "/tmp/flash-stage"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "/tmp/flash-stage/sdk-source")

    def test_installer_does_not_install_or_configure_packet_capture(self):
        source = INSTALLER.read_text(encoding="utf-8")
        self.assertIn("apt_try_optional_install", source)
        self.assertIn("required_packages", source)
        self.assertNotIn("capture_packages", source)
        self.assertNotIn("enable_packet_capture_access", source)
        self.assertNotIn("write_capture_service", source)
        self.assertNotIn("tshark", source.lower())
        self.assertNotIn("nodejs npm", source)
        self.assertIn("NodeSource Node.js", source)
        self.assertIn("ChatGPT SDK build will be skipped", source)


    def test_installer_reports_windows_10_undercover_hud_version(self):
        source = INSTALLER.read_text(encoding="utf-8")
        self.assertIn("APP_VERSION='3.4.0'", source)
        self.assertRegex(source, r"does\s+not toggle or modify it")

    def test_installer_manages_one_panel_cache_and_on_demand_chat(self):
        source = INSTALLER.read_text(encoding="utf-8")
        for marker in (
            "PANEL_IDS=(system)",
            "LEGACY_PANEL_IDS=",
            "start_panel",
            "stop_panel",
            "panel_pids",
            "PANEL_CONFIG_DIR",
            "One compact",
            "start_background_services",
            "write_cache_service",
            "cleanup_obsolete_panel_configs",
            "install_chatgpt_sdk",
            "--stop-bridge",
            "CHAT_PROGRAM",
            "CHAT_BRIDGE",
            "CHATGPT_SDK_COMMIT",
            "secret-tool",
        ):
            self.assertIn(marker, source)
        self.assertNotIn("write_capture_service", source)
        self.assertNotIn("write_chat_autostart", source)


    def test_packet_capture_command_is_metadata_only_and_disables_promiscuous_mode(self):
        command = packet_monitor.build_tshark_command("wlan0")
        self.assertIn("-p", command)
        self.assertIn("-s", command)
        self.assertEqual(command[command.index("-s") + 1], "128")
        self.assertIn("-n", command)
        self.assertIn("-T", command)
        self.assertIn("fields", command)
        self.assertIn("-i", command)
        self.assertIn("wlan0", command)
        self.assertNotIn("-w", command)
        self.assertNotIn("-x", command)
        self.assertNotIn("data.data", command)
        self.assertNotIn("tcp.payload", command)

    def test_tshark_row_parser_extracts_only_header_metadata(self):
        row = "1735000000.125000\t128\teth:ethertype:ip:tcp:tls\t192.0.2.10\t198.51.100.20\t\t\t51514\t443\t\t\t0x0018\t"
        packet = packet_monitor.parse_tshark_line(row)
        self.assertEqual(packet["length"], 128)
        self.assertEqual(packet["src"], "192.0.2.10")
        self.assertEqual(packet["dst"], "198.51.100.20")
        self.assertEqual(packet["sport"], 51514)
        self.assertEqual(packet["dport"], 443)
        self.assertEqual(packet["protocol"], "TLS")
        self.assertNotIn("payload", packet)

    def test_packet_aggregator_tracks_rates_protocols_peers_and_bounded_recent_events(self):
        tracker = packet_monitor.PacketAggregator(max_events=3, retention_seconds=120)
        tracker.ingest({"timestamp": 102.1, "length": 100, "protocol": "TLS", "src": "10.0.0.2", "dst": "1.1.1.1", "sport": 50000, "dport": 443, "tcp_flags": "0x0018"})
        tracker.ingest({"timestamp": 102.3, "length": 200, "protocol": "DNS", "src": "10.0.0.2", "dst": "1.1.1.1", "sport": 53000, "dport": 53, "tcp_flags": ""})
        tracker.ingest({"timestamp": 102.5, "length": 300, "protocol": "TLS", "src": "10.0.0.2", "dst": "9.9.9.9", "sport": 50001, "dport": 443, "tcp_flags": "0x0018"})
        tracker.ingest({"timestamp": 102.9, "length": 400, "protocol": "TCP", "src": "10.0.0.2", "dst": "8.8.8.8", "sport": 50002, "dport": 443, "tcp_flags": "0x0018"})
        state = tracker.snapshot(now=103.0)
        self.assertEqual(state["packets_total"], 4)
        self.assertEqual(state["bytes_total"], 1000)
        self.assertEqual(state["protocols"]["TLS"], 2)
        self.assertEqual(len(state["recent_packets"]), 3)
        self.assertEqual(state["packets_per_second"], 4.0)
        self.assertTrue(state["top_peers"])
        self.assertNotIn("payload", state)
        self.assertTrue(all("payload" not in packet for packet in state["recent_packets"]))

    def test_packet_tracker_expires_old_events_from_rate_window(self):
        tracker = packet_monitor.PacketAggregator(max_events=100, retention_seconds=5)
        tracker.ingest({"timestamp": 10.0, "length": 64, "protocol": "UDP", "src": "10.0.0.2", "dst": "1.1.1.1", "sport": 1, "dport": 2, "tcp_flags": ""})
        tracker.ingest({"timestamp": 20.0, "length": 128, "protocol": "TCP", "src": "10.0.0.2", "dst": "8.8.8.8", "sport": 2, "dport": 3, "tcp_flags": ""})
        state = tracker.snapshot(now=20.0)
        self.assertEqual(len(state["recent_packets"]), 1)
        self.assertEqual(state["packets_per_second"], 1.0)

    def test_packet_monitor_cli_documents_metadata_only_capture(self):
        result = subprocess.run([sys.executable, str(PACKET_MONITOR), "--help"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--interface", result.stdout)
        self.assertIn("metadata", result.stdout.lower())

    def test_data_collector_exposes_capture_security_events_and_developer_widgets(self):
        result = subprocess.run([sys.executable, str(DATA_PROGRAM), "--help"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        for command in ("capture", "developer", "events", "kernel"):
            self.assertIn(command, result.stdout)

    def test_packet_metadata_log_is_bounded_and_excludes_payload_fields(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "packet-metadata.jsonl"
            packet = {
                "timestamp": 1735000000.5, "length": 96, "protocol": "TLS",
                "src": "10.0.0.2", "dst": "1.1.1.1", "sport": 50000, "dport": 443,
                "tcp_flags": "0x0018", "dns_response": False, "payload": "SECRET MUST NOT BE WRITTEN",
            }
            packet_monitor.append_metadata(path, packet, max_bytes=1024, backups=1)
            saved = path.read_text(encoding="utf-8")
            self.assertNotIn("SECRET", saved)
            self.assertNotIn("payload", saved.lower())
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertIn('"protocol":"TLS"', saved)


    def test_compact_cache_renderer_formats_three_sections_as_lines(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            cache_root = Path(temp_dir) / "cache"
            target = cache_root / "flash-elliot-widgets" / "dashboard.json"
            target.parent.mkdir(parents=True)
            target.write_text(
                '{"sections":{"telemetry":"CPU 10%\\nRAM 50%","network":"RX 1 MiB/s","processes":"123 firefox"},"updated_at":1000}',
                encoding="utf-8",
            )
            with mock.patch.dict(os.environ, {"XDG_CACHE_HOME": str(cache_root)}):
                rendered = widget_data.render_cached_section("compact")
        self.assertEqual(
            rendered,
            "SYSTEM\nCPU 10%\nRAM 50%\n\nNETWORK\nRX 1 MiB/s\n\nTOP RESOURCE USERS\n123 firefox",
        )

    def test_shared_dashboard_cache_samples_only_three_low_cost_sections(self):
        collector = DATA_PROGRAM.read_text(encoding="utf-8")
        installer = INSTALLER.read_text(encoding="utf-8")
        self.assertIn("serve_dashboard_cache", collector)
        self.assertIn("concurrent.futures.ThreadPoolExecutor(max_workers=2,", collector)
        self.assertIn("import concurrent.futures", collector)
        self.assertIn("render_cached_section", collector)
        self.assertIn('"telemetry": (collect_telemetry, 5.0)', collector)
        self.assertIn('"network": (collect_network, 5.0)', collector)
        self.assertIn('"processes": (collect_processes, 30.0)', collector)
        self.assertIn('if section == "compact":', collector)
        self.assertIn("time.sleep(1.0)", collector)
        self.assertIn('"CPUQuota=2%"', installer)
        self.assertIn('"MemoryMax=96M"', installer)
        self.assertIn('"Nice=10"', installer)
        self.assertIn("flash-elliot-widget-cache.service", installer)
        self.assertIn("cache compact", PANEL_CONFIGS["system"].read_text(encoding="utf-8"))

    def test_packet_capture_is_local_nonpromiscuous_snaplen_limited_and_payload_free(self):
        source = PACKET_MONITOR.read_text(encoding="utf-8")
        command = packet_monitor.build_tshark_command("wlan0")
        self.assertIn("wlan0", command)
        self.assertEqual(command[command.index("-s") + 1], "128")
        self.assertIn("-p", command)
        self.assertNotIn("-w", command)
        self.assertNotIn("-x", command)
        self.assertNotIn("tcp.payload", command)
        self.assertNotIn("dns.qry.name", command)
        self.assertIn("append_metadata", source)
        self.assertIn("MAX_RECENT_EVENTS", source)
        self.assertIn("packet-metadata.jsonl", source)

    def test_mini_chat_uses_keyring_credentials_not_plaintext_settings(self):
        compile_result = subprocess.run([sys.executable, "-m", "py_compile", str(CHAT_PROGRAM)],
                                        capture_output=True, text=True)
        self.assertEqual(compile_result.returncode, 0, compile_result.stderr)
        help_result = subprocess.run([sys.executable, str(CHAT_PROGRAM), "--help"],
                                     capture_output=True, text=True)
        self.assertEqual(help_result.returncode, 0, help_result.stderr)
        for option in ("--toggle", "--stop", "--stop-bridge", "--start-minimized"):
            self.assertIn(option, help_result.stdout)
        with tempfile.TemporaryDirectory() as temp_dir:
            config_dir = Path(temp_dir) / "config"
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(config_dir)}):
                mini_chat.save_config({
                    "provider": "deepseek", "deepseek_model": "deepseek-flash",
                    "gemini_model": "gemini-3.8-flash", "google_project_id": "test-project-12345",
                    "google_location": "us-central1", "max_output_tokens": 1024,
                })
                saved = mini_chat.config_path().read_text(encoding="utf-8")
                loaded = mini_chat.load_config()
                mode = mini_chat.config_path().stat().st_mode & 0o777
            self.assertEqual(loaded["provider"], "deepseek")
            self.assertEqual(loaded["deepseek_model"], "deepseek-flash")
            self.assertEqual(mini_chat.DEFAULT_MODELS["gemini"], "gemini-3.8-flash")
            self.assertEqual(mini_chat.DEFAULT_MODELS["deepseek"], "deepseek-flash")
            self.assertNotIn("api_key", saved)
            self.assertNotIn("secret", saved.lower())
            self.assertEqual(mode, 0o600)

    def test_chatgpt_bridge_uses_official_sdk_and_linux_secret_service_encryption(self):
        source = CHAT_BRIDGE.read_text(encoding="utf-8")
        self.assertIn("createChatGPT", source)
        self.assertIn("secret-tool", source)
        self.assertIn("aes-256-gcm", source)
        self.assertIn("auth.openai.com", source)
        self.assertIn('action === "shutdown"', source)
        self.assertNotIn("document.cookie", source.lower())
        self.assertNotIn("chrome_cookie", source.lower())
        node = shutil.which("node")
        if node:
            checked = subprocess.run([node, "--check", str(CHAT_BRIDGE)], capture_output=True, text=True)
            self.assertEqual(checked.returncode, 0, checked.stderr)

    def test_collector_is_read_only_and_does_not_change_network_policy(self):
        source = DATA_PROGRAM.read_text(encoding="utf-8").lower()
        for forbidden in ("tcpdump", "scapy", "iptables -f", "nft flush", "ip link set", "ethtool -s"):
            self.assertNotIn(forbidden, source)
        self.assertIn("/proc/net/route", source)
        self.assertIn("rx_bytes", source)
        self.assertIn("tx_bytes", source)
        for function in ("collect_processes", "collect_connections", "collect_security", "collect_storage"):
            self.assertIn(function, source)



    def test_all_users_uninstall_is_documented_and_requires_explicit_purge(self):
        help_result = subprocess.run(
            ["bash", str(INSTALLER), "help"], capture_output=True, text=True
        )
        self.assertEqual(help_result.returncode, 0, help_result.stderr)
        self.assertIn("uninstall --all-users --purge", help_result.stdout)
        refused = subprocess.run(
            ["bash", str(INSTALLER), "uninstall", "--all-users"],
            capture_output=True, text=True,
        )
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("requires --purge", refused.stderr)

    def test_all_users_uninstall_targets_only_managed_widget_files(self):
        source = INSTALLER.read_text(encoding="utf-8")
        for marker in (
            "uninstall_all_users",
            "/etc/passwd",
            "uid >= 1000",
            "flash-elliot-widgets",
            "flash-elliot-widget-cache.service",
            "flash-elliot-packet-monitor.service",
            "flash-elliot-mini-chat",
            "terminate_managed_user_processes",
        ):
            self.assertIn(marker, source)
        self.assertIn("Do not remove the user's other Conky configs", source)

    def test_all_user_uninstall_tracks_and_purges_only_flash_owned_apt_packages(self):
        source = INSTALLER.read_text(encoding="utf-8")
        for marker in (
            "APT_STATE_DIR='/var/lib/flash-elliot-desktop-widgets'",
            "apt_installed_package_list",
            'apt_packages_before_text="$(apt_installed_package_list)"',
            'apt_packages_after_text="$(apt_installed_package_list)"',
            "Could not enumerate installed APT packages before dependency installation",
            "Could not enumerate installed APT packages after dependency installation",
            "record_apt_package_delta",
            "comm -13",
            "purge_apt_dependencies",
            "apt-get -s",
            "--no-auto-remove",
            "purge -y --no-auto-remove",
            "python3-minimal",
            "purge_apt_legacy",
        ):
            self.assertIn(marker, source)
        self.assertNotIn("apt-get autoremove", source)
        self.assertNotIn("APT dependencies are left installed", source)

    def test_legacy_apt_package_purge_requires_explicit_all_users_opt_in(self):
        help_result = subprocess.run(
            ["bash", str(INSTALLER), "help"], capture_output=True, text=True
        )
        self.assertEqual(help_result.returncode, 0, help_result.stderr)
        self.assertIn("--purge-apt", help_result.stdout)
        refused = subprocess.run(
            ["bash", str(INSTALLER), "uninstall", "--purge-apt"],
            capture_output=True, text=True,
        )
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("requires --all-users --purge", refused.stderr)

if __name__ == "__main__":
    unittest.main()
