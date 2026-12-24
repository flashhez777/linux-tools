#!/usr/bin/env python3
"""Read-only local telemetry and optional public crypto market data for Conky."""
from __future__ import annotations

import argparse
import concurrent.futures
import fcntl
import json
import math
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

APP_NAME = "FLASH Elliot Desktop Widgets"
DEFAULT_COINS = ["bitcoin", "ethereum", "solana"]
COIN_SYMBOLS = {"bitcoin": "BTC", "ethereum": "ETH", "solana": "SOL"}
DEFAULT_CURRENCY = "usd"
COINGECKO_URL = "https://api.coingecko.com/api/v3/simple/price"
USER_AGENT = "FLASH-Elliot-Desktop-Widgets/1.0 (+https://github.com/flashhez777/linux-tools)"


def config_home() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))


def cache_home() -> Path:
    return Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))


def config_path() -> Path:
    return config_home() / "flash-elliot-widgets" / "config.json"


def state_path() -> Path:
    return cache_home() / "flash-elliot-widgets" / "telemetry.json"


def crypto_cache_path() -> Path:
    return cache_home() / "flash-elliot-widgets" / "crypto.json"


def read_json(path: Path) -> dict[str, Any]:
    try:
        if path.is_symlink() or not path.is_file():
            return {}
        raw = path.read_text(encoding="utf-8")
        value = json.loads(raw)
        return value if isinstance(value, dict) else {}
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {}


def write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        path.parent.chmod(0o700)
    except OSError:
        pass
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, separators=(",", ":"), sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temp_name, 0o600)
        os.replace(temp_name, path)
    except Exception:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


def parse_meminfo(text: str) -> dict[str, int]:
    values: dict[str, int] = {}
    for line in text.splitlines():
        match = re.match(r"^([A-Za-z_()]+):\s+(\d+)", line)
        if match:
            values[match.group(1)] = int(match.group(2)) * 1024
    return values


def parse_cpu_counters(text: str) -> tuple[int, int] | None:
    first = text.splitlines()[0] if text.splitlines() else ""
    fields = first.split()
    if len(fields) < 5 or fields[0] != "cpu":
        return None
    try:
        counters = [int(value) for value in fields[1:]]
    except ValueError:
        return None
    total = sum(counters)
    idle = counters[3] + (counters[4] if len(counters) > 4 else 0)
    return total, idle


def cpu_usage(previous: Any, current: tuple[int, int] | None) -> float | None:
    if not isinstance(previous, dict) or current is None:
        return None
    try:
        old_total = int(previous["total"])
        old_idle = int(previous["idle"])
        total_delta = current[0] - old_total
        idle_delta = current[1] - old_idle
    except (KeyError, TypeError, ValueError):
        return None
    if total_delta <= 0:
        return None
    return max(0.0, min(100.0, 100.0 * (1.0 - idle_delta / total_delta)))


def default_interface(route_text: str) -> str | None:
    candidates: list[tuple[int, str]] = []
    for line in route_text.splitlines()[1:]:
        fields = line.split()
        if len(fields) < 7 or fields[1] != "00000000":
            continue
        try:
            flags = int(fields[3], 16)
            metric = int(fields[6])
        except ValueError:
            continue
        if flags & 0x1 and fields[0] != "lo":
            candidates.append((metric, fields[0]))
    return min(candidates)[1] if candidates else None


def bytes_per_second(previous: Any, current: int, elapsed: float) -> float | None:
    try:
        before = int(previous)
    except (TypeError, ValueError):
        return None
    if elapsed <= 0 or current < before:
        return None
    return (current - before) / elapsed


def format_rate(value: float | None) -> str:
    if value is None or not math.isfinite(value) or value < 0:
        return "--"
    if value >= 1024 * 1024:
        return f"{value / (1024 * 1024):.1f} MiB/s"
    if value >= 1024:
        return f"{value / 1024:.0f} KiB/s"
    return f"{value:.0f} B/s"


def format_bytes(value: int) -> str:
    size = float(max(0, value))
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if size < 1024 or unit == "TiB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{size:.0f} {unit}"
        size /= 1024
    return f"{size:.1f} TiB"


def read_int(path: Path) -> int | None:
    try:
        if path.is_symlink():
            return None
        return int(path.read_text(encoding="ascii").strip())
    except (OSError, UnicodeError, ValueError):
        return None


def get_ipv4_address(interface: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,15}", interface):
        return "unavailable"
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            request = struct.pack("256s", interface.encode("ascii")[:15])
            response = fcntl.ioctl(sock.fileno(), 0x8915, request)
            return socket.inet_ntoa(response[20:24])
        finally:
            sock.close()
    except OSError:
        return "unavailable"


def detect_vpn_interfaces() -> list[str]:
    names: list[str] = []
    net_root = Path("/sys/class/net")
    prefixes = ("tun", "tap", "wg", "tailscale", "zt", "proton", "warp")
    try:
        for entry in net_root.iterdir():
            if entry.name.startswith(prefixes):
                state = (entry / "operstate").read_text(encoding="ascii").strip()
                if state in {"up", "unknown"}:
                    names.append(entry.name)
    except OSError:
        pass
    return sorted(names)


def read_temperature() -> str:
    preferred: list[tuple[int, str]] = []
    fallback: list[tuple[int, str]] = []
    for sensor in Path("/sys/class/hwmon").glob("hwmon*/temp*_input"):
        value = read_int(sensor)
        if value is None or not -20000 <= value <= 150000:
            continue
        label_file = sensor.with_name(sensor.name.replace("_input", "_label"))
        try:
            label = label_file.read_text(encoding="utf-8").strip().lower()
        except OSError:
            label = ""
        item = (value, label)
        if any(word in label for word in ("cpu", "package", "tctl", "tdie", "core")):
            preferred.append(item)
        else:
            fallback.append(item)
    candidates = preferred or fallback
    if candidates:
        value, _ = max(candidates, key=lambda item: item[0])
        return f"{value / 1000:.0f}°C"
    for sensor in Path("/sys/class/thermal").glob("thermal_zone*/temp"):
        value = read_int(sensor)
        if value is not None and -20000 <= value <= 150000:
            return f"{value / 1000:.0f}°C"
    return "not exposed"


def gpu_summary() -> str:
    nvidia_smi = shutil.which("nvidia-smi")
    if nvidia_smi:
        try:
            result = subprocess.run(
                [nvidia_smi, "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu",
                 "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=2, check=False,
            )
            first = result.stdout.splitlines()[0].strip() if result.returncode == 0 and result.stdout else ""
            fields = [part.strip() for part in first.split(",")]
            if len(fields) >= 5:
                name = fields[0][:22]
                return f"GPU  {fields[1]}%  {name}  VRAM {fields[2]}/{fields[3]} MiB  {fields[4]}°C"
        except (OSError, subprocess.TimeoutExpired):
            pass

    for card in sorted(Path("/sys/class/drm").glob("card[0-9]*/device")):
        busy = read_int(card / "gpu_busy_percent")
        if busy is None:
            continue
        used = read_int(card / "mem_info_vram_used")
        total = read_int(card / "mem_info_vram_total")
        if used is not None and total:
            return f"GPU  {busy}%  VRAM {format_bytes(used)}/{format_bytes(total)}"
        return f"GPU  {busy}%  (driver telemetry)"
    return "GPU  telemetry unavailable"


def collect_telemetry() -> str:
    state_file = state_path()
    previous = read_json(state_file)
    now = time.time()

    try:
        cpu_text = Path("/proc/stat").read_text(encoding="ascii")
    except OSError:
        cpu_text = ""
    cpu_counters = parse_cpu_counters(cpu_text)
    cpu_pct = cpu_usage(previous.get("cpu"), cpu_counters)
    new_state = dict(previous)
    new_state["cpu_time"] = now
    if cpu_counters:
        new_state["cpu"] = {"total": cpu_counters[0], "idle": cpu_counters[1]}
    try:
        write_json_atomic(state_file, new_state)
    except OSError:
        pass

    try:
        meminfo = parse_meminfo(Path("/proc/meminfo").read_text(encoding="ascii"))
    except OSError:
        meminfo = {}
    total_mem = meminfo.get("MemTotal", 0)
    available_mem = meminfo.get("MemAvailable", 0)
    used_mem = max(0, total_mem - available_mem)
    mem_percent = (100.0 * used_mem / total_mem) if total_mem else 0.0
    swap_total = meminfo.get("SwapTotal", 0)
    swap_used = max(0, swap_total - meminfo.get("SwapFree", swap_total))

    try:
        uptime_seconds = float(Path("/proc/uptime").read_text(encoding="ascii").split()[0])
    except (OSError, ValueError, IndexError):
        uptime_seconds = 0.0
    uptime_hours = int(uptime_seconds // 3600)
    uptime_days, remainder = divmod(uptime_hours, 24)
    uptime_label = f"{uptime_days}d {remainder:02d}h" if uptime_days else f"{remainder:02d}h"

    try:
        load = " ".join(f"{value:.2f}" for value in os.getloadavg())
    except OSError:
        load = "unavailable"
    try:
        disk = shutil.disk_usage("/")
        disk_label = f"{format_bytes(disk.free)} free / {format_bytes(disk.total)}"
    except OSError:
        disk_label = "unavailable"

    cpu_label = f"{cpu_pct:.0f}%" if cpu_pct is not None else "sampling"
    return "\n".join([
        f"HOST  {socket.gethostname()[:32]}   UP  {uptime_label}",
        f"CPU   {cpu_label:>9}   LOAD  {load}",
        f"TEMP  {read_temperature():>9}   RAM  {format_bytes(used_mem)}/{format_bytes(total_mem)} ({mem_percent:.0f}%)",
        f"SWAP  {format_bytes(swap_used)}/{format_bytes(swap_total)}   DISK  {disk_label}",
        gpu_summary(),
    ])


def collect_network() -> str:
    state_file = cache_home() / "flash-elliot-widgets" / "network.json"
    previous = read_json(state_file)
    now = time.time()
    route_text = ""
    try:
        route_text = Path("/proc/net/route").read_text(encoding="ascii")
    except OSError:
        pass
    interface = default_interface(route_text)
    rx_rate = tx_rate = None
    local_ip = "unavailable"
    if interface:
        rx = read_int(Path(f"/sys/class/net/{interface}/statistics/rx_bytes"))
        tx = read_int(Path(f"/sys/class/net/{interface}/statistics/tx_bytes"))
        old_net = previous.get("network", {})
        elapsed_value = previous.get("network_time", now)
        elapsed = now - float(elapsed_value) if isinstance(elapsed_value, (int, float)) else 0.0
        rx_rate = bytes_per_second(old_net.get("rx"), rx, elapsed) if rx is not None else None
        tx_rate = bytes_per_second(old_net.get("tx"), tx, elapsed) if tx is not None else None
        if rx is not None and tx is not None:
            new_state = dict(previous)
            new_state["network"] = {"interface": interface, "rx": rx, "tx": tx}
            new_state["network_time"] = now
            try:
                write_json_atomic(state_file, new_state)
            except OSError:
                pass
        local_ip = get_ipv4_address(interface)

    vpn = detect_vpn_interfaces()
    vpn_label = ", ".join(vpn[:3]) if vpn else "not detected"
    return "\n".join([
        f"NET   {interface or 'no default route'}   IPv4  {local_ip}",
        f"RX    {format_rate(rx_rate):>12}   TX  {format_rate(tx_rate)}",
        f"VPN   {vpn_label}",
    ])


def load_crypto_config() -> tuple[list[str], str, int]:
    config = read_json(config_path())
    raw_coins = config.get("coins", DEFAULT_COINS)
    if not isinstance(raw_coins, list):
        raw_coins = DEFAULT_COINS
    coins = [value.strip().lower() for value in raw_coins if isinstance(value, str) and re.fullmatch(r"[a-z0-9-]{1,40}", value.strip().lower())]
    coins = list(dict.fromkeys(coins))[:12]
    currency = config.get("currency", DEFAULT_CURRENCY)
    if not isinstance(currency, str) or not re.fullmatch(r"[a-zA-Z]{2,10}", currency):
        currency = DEFAULT_CURRENCY
    refresh = config.get("refresh_seconds", 300)
    try:
        refresh = max(60, min(3600, int(refresh)))
    except (TypeError, ValueError):
        refresh = 300
    return coins, currency.lower(), refresh


def fetch_crypto_prices(coins: list[str], currency: str) -> dict[str, Any]:
    query = urllib.parse.urlencode({
        "ids": ",".join(coins),
        "vs_currencies": currency,
        "include_24hr_change": "true",
        "include_last_updated_at": "true",
    })
    request = urllib.request.Request(
        f"{COINGECKO_URL}?{query}",
        headers={"Accept": "application/json", "User-Agent": USER_AGENT},
        method="GET",
    )
    config_api_key = read_json(config_path()).get("api_key", "")
    if not isinstance(config_api_key, str):
        config_api_key = ""
    api_key = os.environ.get("COINGECKO_DEMO_API_KEY", config_api_key).strip()
    if api_key and len(api_key) <= 512 and "\r" not in api_key and "\n" not in api_key:
        request.add_header("x-cg-demo-api-key", api_key)
    with urllib.request.urlopen(request, timeout=8) as response:
        if response.status != 200:
            raise urllib.error.HTTPError(request.full_url, response.status, "market API returned non-200", response.headers, None)
        payload = json.loads(response.read(256 * 1024).decode("utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("unexpected market response")
    return payload


def format_crypto_payload(payload: dict[str, Any], coins: list[str], currency: str) -> list[str]:
    lines: list[str] = []
    for coin in coins:
        item = payload.get(coin)
        if not isinstance(item, dict):
            continue
        price = item.get(currency)
        change = item.get(f"{currency}_24h_change")
        if not isinstance(price, (int, float)) or not math.isfinite(float(price)):
            continue
        if isinstance(change, (int, float)) and math.isfinite(float(change)):
            change_label = f"{float(change):+6.2f}%"
        else:
            change_label = "   n/a"
        symbol = COIN_SYMBOLS.get(coin, coin.upper()[:8])
        if currency == "usd":
            price_label = f"${float(price):,.2f}"
        else:
            price_label = f"{float(price):,.2f} {currency.upper()}"
        lines.append(f"{symbol:<8} {price_label:>16}   {change_label}  24H")
    return lines


def collect_crypto() -> str:
    coins, currency, refresh = load_crypto_config()
    if not coins:
        return "Market feed disabled in config.json"

    cache_file = crypto_cache_path()
    cached = read_json(cache_file)
    now = time.time()
    cache_age = now - cached.get("fetched_at", 0) if isinstance(cached.get("fetched_at"), (int, float)) else float("inf")
    same_request = cached.get("coins") == coins and cached.get("currency") == currency
    if same_request and cache_age < refresh and isinstance(cached.get("data"), dict):
        payload = cached["data"]
        stale = False
    else:
        try:
            payload = fetch_crypto_prices(coins, currency)
            write_json_atomic(cache_file, {
                "fetched_at": now,
                "coins": coins,
                "currency": currency,
                "data": payload,
            })
            stale = False
        except (OSError, ValueError, urllib.error.URLError, json.JSONDecodeError):
            if same_request and isinstance(cached.get("data"), dict):
                payload = cached["data"]
                stale = True
            else:
                return "Market feed unavailable (API/network); retrying later"

    lines = format_crypto_payload(payload, coins, currency)
    if not lines:
        return "No market quotes returned"
    age_minutes = max(0, int((now - float(cached.get("fetched_at", now))) / 60)) if stale else 0
    lines.append(f"{'STALE CACHE' if stale else 'LIVE / CACHED'}  {currency.upper()}  {age_minutes}m old" if stale else f"COINGECKO  {currency.upper()}  {refresh}s cache")
    return "\n".join(lines)



def parse_cpu_core_counters(text: str) -> dict[str, tuple[int, int]]:
    result: dict[str, tuple[int, int]] = {}
    for line in text.splitlines():
        fields = line.split()
        if not fields or not re.fullmatch(r"cpu[0-9]+", fields[0]) or len(fields) < 5:
            continue
        try:
            values = [int(value) for value in fields[1:]]
        except ValueError:
            continue
        result[fields[0]] = (sum(values), values[3] + (values[4] if len(values) > 4 else 0))
    return result


def cpu_core_usage(previous: Any, current: dict[str, tuple[int, int]]) -> dict[str, float | None]:
    old = previous if isinstance(previous, dict) else {}
    output: dict[str, float | None] = {}
    for core, (total, idle) in current.items():
        item = old.get(core, {})
        try:
            total_delta = total - int(item["total"])
            idle_delta = idle - int(item["idle"])
        except (KeyError, TypeError, ValueError):
            output[core] = None
            continue
        output[core] = max(0.0, min(100.0, 100.0 * (1.0 - idle_delta / total_delta))) if total_delta > 0 else None
    return output


def collect_cores() -> str:
    try:
        text = Path("/proc/stat").read_text(encoding="ascii")
    except OSError:
        return "Per-core CPU counters unavailable"
    current = parse_cpu_core_counters(text)
    state_file = cache_home() / "flash-elliot-widgets" / "cores.json"
    previous = read_json(state_file)
    usages = cpu_core_usage(previous.get("cores"), current)
    try:
        write_json_atomic(state_file, {"cores": {
            name: {"total": pair[0], "idle": pair[1]} for name, pair in current.items()
        }})
    except OSError:
        pass
    if not usages:
        return "No per-core CPU counters exported"
    rows = []
    for core in sorted(usages, key=lambda value: int(value[3:])):
        value = usages[core]
        label = "sampling" if value is None else f"{value:5.1f}%"
        bar = ("█" * int(value / 10) + "·" * (10 - int(value / 10))) if value is not None else "··········"
        rows.append(f"{core.upper():<6} {label:>9}  {bar}")
    return "\n".join(rows[:32])


def parse_proc_stat_line(line: str) -> dict[str, Any]:
    left = line.find("(")
    right = line.rfind(")")
    if left < 0 or right <= left:
        raise ValueError("invalid proc stat record")
    pid = int(line[:left].strip())
    name = line[left + 1:right]
    fields = line[right + 1:].strip().split()
    if len(fields) < 13:
        raise ValueError("short proc stat record")
    return {"pid": pid, "name": name, "state": fields[0], "ticks": int(fields[11]) + int(fields[12])}


def collect_processes() -> str:
    previous = read_json(cache_home() / "flash-elliot-widgets" / "processes.json")
    old_items = previous.get("items", {}) if isinstance(previous.get("items"), dict) else {}
    try:
        cpu_line = Path("/proc/stat").read_text(encoding="ascii").splitlines()[0]
        cpu_values = [int(value) for value in cpu_line.split()[1:]]
        current_total = sum(cpu_values)
    except (OSError, ValueError, IndexError):
        current_total = 0
    try:
        old_total = int(previous.get("total", 0))
    except (TypeError, ValueError):
        old_total = 0
    total_delta = current_total - old_total
    try:
        mem_total = parse_meminfo(Path("/proc/meminfo").read_text(encoding="ascii")).get("MemTotal", 0)
    except OSError:
        mem_total = 0
    page_size = os.sysconf("SC_PAGE_SIZE")
    cpu_count = max(1, os.cpu_count() or 1)
    rows: list[tuple[float, float, str]] = []
    new_items: dict[str, dict[str, Any]] = {}
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            stat = parse_proc_stat_line((entry / "stat").read_text(encoding="ascii"))
            statm = (entry / "statm").read_text(encoding="ascii").split()
            resident = int(statm[1]) * page_size if len(statm) > 1 else 0
        except (OSError, ValueError, IndexError):
            continue
        pid_key = str(stat["pid"])
        old = old_items.get(pid_key, {}) if isinstance(old_items, dict) else {}
        try:
            delta_ticks = int(stat["ticks"]) - int(old.get("ticks", stat["ticks"]))
        except (TypeError, ValueError):
            delta_ticks = 0
        cpu_percent = max(0.0, min(100.0, 100.0 * delta_ticks * cpu_count / total_delta)) if total_delta > 0 else 0.0
        mem_percent = (100.0 * resident / mem_total) if mem_total else 0.0
        name = re.sub(r"[\r\n\t]", " ", str(stat["name"]))[:24]
        rows.append((cpu_percent, mem_percent, f"{pid_key:>7} {cpu_percent:5.1f}% {mem_percent:5.1f}%  {name}"))
        new_items[pid_key] = {"ticks": int(stat["ticks"])}
    try:
        write_json_atomic(cache_home() / "flash-elliot-widgets" / "processes.json", {
            "total": current_total, "items": new_items
        })
    except OSError:
        pass
    if not rows:
        return "Process table unavailable"
    top_cpu = sorted(rows, key=lambda row: row[0], reverse=True)[:8]
    top_mem = sorted(rows, key=lambda row: row[1], reverse=True)[:4]
    lines = ["PID      CPU   RAM  PROCESS", *[row[2] for row in top_cpu],
             "", "TOP MEMORY", *[row[2] for row in top_mem]]
    return "\n".join(lines)


TCP_STATES = {
    "01": "ESTABLISHED", "02": "SYN_SENT", "03": "SYN_RECV", "04": "FIN_WAIT1",
    "05": "FIN_WAIT2", "06": "TIME_WAIT", "07": "CLOSE", "08": "CLOSE_WAIT",
    "09": "LAST_ACK", "0A": "LISTEN", "0B": "CLOSING",
}


def parse_socket_table(text: str) -> dict[str, Any]:
    counts: dict[str, int] = {}
    ports: set[int] = set()
    for line in text.splitlines()[1:]:
        fields = line.split()
        if len(fields) < 4:
            continue
        local = fields[1]
        state = fields[3].upper()
        label = TCP_STATES.get(state, "OTHER")
        counts[label] = counts.get(label, 0) + 1
        try:
            port = int(local.rsplit(":", 1)[1], 16)
        except (IndexError, ValueError):
            continue
        if label == "LISTEN" and 0 < port <= 65535:
            ports.add(port)
    counts["listening_ports"] = sorted(ports)
    return counts


def parse_socket_owners(text: str) -> list[str]:
    """Parse ss -tupn output into bounded process/PID/local/peer attribution rows."""
    rows: list[str] = []
    for line in text.splitlines()[1:]:
        fields = line.split()
        if len(fields) < 6:
            continue
        owner = re.search(r'users:\(\("([^"]+)",pid=(\d+)', line)
        if not owner:
            continue
        process_name, process_pid = owner.group(1)[:18], owner.group(2)
        rows.append(f"{process_pid:>7} {process_name:<18} {fields[4][:26]} > {fields[5][:26]}")
        if len(rows) >= 6:
            break
    return rows


def collect_connections() -> str:
    aggregate: dict[str, int] = {}
    ports: set[int] = set()
    tcp_total = udp_total = 0
    for name in ("tcp", "tcp6"):
        try:
            parsed = parse_socket_table(Path(f"/proc/net/{name}").read_text(encoding="ascii"))
        except OSError:
            continue
        for key, value in parsed.items():
            if key == "listening_ports":
                ports.update(value)
            else:
                aggregate[key] = aggregate.get(key, 0) + value
                tcp_total += value
    for name in ("udp", "udp6"):
        try:
            lines = Path(f"/proc/net/{name}").read_text(encoding="ascii").splitlines()
            udp_total += max(0, len(lines) - 1)
        except OSError:
            pass
    listening = sorted(ports)
    port_label = ", ".join(str(port) for port in listening[:12]) if listening else "none visible"
    socket_table = _run_readonly_command(["ss", "-tupn"], timeout=1.5)
    owner_rows = parse_socket_owners(socket_table)
    return "\n".join([
        f"TCP  {tcp_total}  UDP  {udp_total}",
        f"LISTEN {aggregate.get('LISTEN', 0)}  ESTAB {aggregate.get('ESTABLISHED', 0)}  TIME_WAIT {aggregate.get('TIME_WAIT', 0)}",
        f"CLOSE_WAIT {aggregate.get('CLOSE_WAIT', 0)}  SYN_RECV {aggregate.get('SYN_RECV', 0)}",
        f"LOCAL LISTEN PORTS  {port_label}",
        "",
        "PROCESS SOCKET OWNERS (ss -tupn; permissions may hide rows)",
        *(owner_rows or ["No process-owned socket rows exposed"]),
        "Counts are local kernel socket metadata; no payload capture.",
    ])


def parse_pressure_text(text: str) -> dict[str, float]:
    result: dict[str, float] = {}
    for line in text.splitlines():
        fields = line.split()
        if not fields:
            continue
        value = next((field.split("=", 1)[1] for field in fields[1:] if field.startswith("avg10=")), None)
        if value is not None:
            try:
                result[fields[0]] = float(value)
            except ValueError:
                pass
    return result


def collect_hardware() -> str:
    lines: list[str] = []
    try:
        cpuinfo = Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="replace")
        model = next((line.split(":", 1)[1].strip() for line in cpuinfo.splitlines()
                      if line.lower().startswith(("model name", "hardware", "processor")) and ":" in line), "CPU model unavailable")
    except OSError:
        model = "CPU model unavailable"
    lines.append(f"CPU  {model[:58]}")
    lines.append(f"CORES {os.cpu_count() or 'unknown'}  ARCH {os.uname().machine}")
    freq_values = []
    for path in Path("/sys/devices/system/cpu").glob("cpu[0-9]*/cpufreq/scaling_cur_freq"):
        value = read_int(path)
        if value:
            freq_values.append(value / 1000)
    if freq_values:
        lines.append(f"CPU FREQ  {min(freq_values):.0f}-{max(freq_values):.0f} MHz")
    else:
        lines.append("CPU FREQ  not exported")
    gpu_count = 0
    for device in sorted(Path("/sys/bus/pci/devices").glob("*/")):
        try:
            vendor = (device / "vendor").read_text(encoding="ascii").strip()
            dev_id = (device / "device").read_text(encoding="ascii").strip()
        except OSError:
            continue
        if vendor not in {"0x10de", "0x1002", "0x8086"}:
            continue
        driver_path = device / "driver"
        try:
            driver = driver_path.resolve().name if driver_path.exists() else "unbound"
        except OSError:
            driver = "unknown"
        lines.append(f"GPU {vendor}/{dev_id}  DRIVER {driver}"[:78])
        gpu_count += 1
        if gpu_count >= 4:
            break
    if not gpu_count:
        lines.append("GPU PCI devices not detected")
    lines.append(gpu_summary())
    sensor_rows = []
    for sensor in Path("/sys/class/hwmon").glob("hwmon*/temp*_input"):
        value = read_int(sensor)
        if value is None or not -20000 <= value <= 150000:
            continue
        label_path = sensor.with_name(sensor.name.replace("_input", "_label"))
        try:
            label = label_path.read_text(encoding="utf-8").strip()
        except OSError:
            label = sensor.parent.name
        sensor_rows.append(f"{label[:14]:<14} {value / 1000:5.1f}°C")
    lines.append("THERMAL SENSORS")
    lines.extend(sensor_rows[:5] or ["No hwmon temperature channels exposed"])
    for supply in sorted(Path("/sys/class/power_supply").glob("*")):
        try:
            kind = (supply / "type").read_text(encoding="ascii").strip()
        except OSError:
            continue
        if kind != "Battery":
            continue
        capacity = read_int(supply / "capacity")
        try:
            status = (supply / "status").read_text(encoding="ascii").strip()
        except OSError:
            status = "unknown"
        lines.append(f"BATTERY {capacity if capacity is not None else 'n/a'}%  {status}")
    return "\n".join(lines)


def _read_first(path: Path, default: str = "not exposed") -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip().replace("\n", " ")[:90]
    except OSError:
        return default


def collect_security() -> str:
    apparmor = _read_first(Path("/sys/module/apparmor/parameters/enabled"), "not loaded")
    aslr = _read_first(Path("/proc/sys/kernel/randomize_va_space"), "unknown")
    lockdown = _read_first(Path("/sys/kernel/security/lockdown"), "not exposed")
    lockdown_match = re.search(r"\[([^]]+)\]", lockdown)
    if lockdown_match:
        lockdown = lockdown_match.group(1)
    secureboot = "unknown / not readable"
    for path in Path("/sys/firmware/efi/efivars").glob("SecureBoot-*"):
        try:
            value = path.read_bytes()
            if len(value) >= 5:
                secureboot = "enabled" if value[4] else "disabled"
                break
        except OSError:
            continue
    return "\n".join([
        f"KERNEL  {os.uname().release}",
        f"APPARMOR {apparmor}",
        f"ASLR    {aslr}  (2 = full randomization)",
        f"LOCKDOWN {lockdown}",
        f"SECURE BOOT {secureboot}",
    ])


def collect_storage() -> str:
    state_file = cache_home() / "flash-elliot-widgets" / "block-io.json"
    previous = read_json(state_file)
    now = time.time()
    old_devices = previous.get("devices", {}) if isinstance(previous.get("devices"), dict) else {}
    devices: dict[str, dict[str, int]] = {}
    io_rows: list[str] = []
    for stat_path in sorted(Path("/sys/block").glob("*/stat")):
        name = stat_path.parent.name
        try:
            fields = [int(value) for value in stat_path.read_text(encoding="ascii").split()]
            if len(fields) < 7:
                continue
            read_bytes, write_bytes = fields[2] * 512, fields[6] * 512
        except (OSError, ValueError):
            continue
        old = old_devices.get(name, {})
        try:
            elapsed = max(0.001, now - float(previous.get("time", now)))
            read_rate = bytes_per_second(old.get("read"), read_bytes, elapsed)
            write_rate = bytes_per_second(old.get("write"), write_bytes, elapsed)
        except (TypeError, ValueError):
            read_rate = write_rate = None
        devices[name] = {"read": read_bytes, "write": write_bytes}
        io_rows.append(f"{name:<10} READ {format_rate(read_rate):>10}  WRITE {format_rate(write_rate):>10}")
    try:
        write_json_atomic(state_file, {"time": now, "devices": devices})
    except OSError:
        pass

    fs_rows: list[str] = []
    try:
        mounts = Path("/proc/mounts").read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        mounts = []
    seen: set[str] = set()
    excluded = {"proc", "sysfs", "devtmpfs", "devpts", "tmpfs", "cgroup", "cgroup2", "overlay",
                "squashfs", "securityfs", "pstore", "tracefs", "debugfs", "fusectl", "mqueue"}
    for line in mounts:
        fields = line.split()
        if len(fields) < 3 or fields[2] in excluded:
            continue
        mountpoint = fields[1].replace(chr(92) + "040", " ")
        if mountpoint in seen or not mountpoint.startswith("/"):
            continue
        seen.add(mountpoint)
        try:
            usage = shutil.disk_usage(mountpoint)
        except OSError:
            continue
        used_percent = 100.0 * usage.used / usage.total if usage.total else 0.0
        fs_rows.append(f"{mountpoint[:16]:<16} {used_percent:5.1f}%  {format_bytes(usage.used)}/{format_bytes(usage.total)}")
        if len(fs_rows) >= 6:
            break
    try:
        pressure_text = Path("/proc/pressure/io").read_text(encoding="ascii")
        pressure = parse_pressure_text(pressure_text)
    except OSError:
        pressure = {}
    pressure_label = "  ".join(f"{key.upper()} {value:.2f}" for key, value in pressure.items()) or "not exported"
    return "\n".join([
        "BLOCK DEVICE THROUGHPUT",
        *(io_rows[:6] or ["No block I/O counters exposed"]),
        "",
        "FILESYSTEM CAPACITY",
        *(fs_rows or ["No mounted filesystem capacity available"]),
        f"IO PRESSURE avg10  {pressure_label}",
    ])


def _run_readonly_command(arguments: list[str], timeout: float = 1.5) -> str:
    try:
        result = subprocess.run(arguments, capture_output=True, text=True, timeout=timeout, check=False)
        return result.stdout.strip() if result.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def collect_capture() -> str:
    path = cache_home() / "flash-elliot-widgets" / "packet-state.json"
    state = read_json(path)
    if not state:
        return "CAPTURE  NOT STARTED\nInstall tshark/dumpcap and enable the local packet metadata service."
    if not state.get("capturing"):
        reason = str(state.get("error", "service stopped"))[:100]
        return f"CAPTURE  OFFLINE  {reason}\nNo payloads or PCAP files are retained."
    lines = [
        f"INTERFACE  {str(state.get('interface', 'unknown'))[:15]}   MODE  NON-PROMISCUOUS",
        f"PACKETS  {int(state.get('packets_total', 0)):,} total   {float(state.get('packets_per_second', 0)):.0f}/s",
        f"TRAFFIC  {format_bytes(int(state.get('bytes_total', 0)))} total   {format_rate(float(state.get('bytes_per_second', 0)))}",
        f"DNS  {int(state.get('dns_queries', 0))} queries / {int(state.get('dns_responses', 0))} replies  (names not stored)",
        "PROTOCOLS  " + (", ".join(f"{key} {value}" for key, value in list(state.get("protocols", {}).items())[:5]) or "sampling"),
    ]
    peers = state.get("top_peers", [])
    if isinstance(peers, list) and peers:
        lines.append("TOP PEERS  " + "  ".join(f"{str(item.get('address', '?'))[:39]} {format_bytes(int(item.get('bytes', 0)))}" for item in peers[:4] if isinstance(item, dict)))
    lines.append("RECENT HEADER EVENTS")
    for item in state.get("recent_packets", [])[-5:]:
        if not isinstance(item, dict):
            continue
        source = f"{item.get('src', '?')}:{item.get('sport', 0)}"
        target = f"{item.get('dst', '?')}:{item.get('dport', 0)}"
        lines.append(f"{str(item.get('protocol', 'OTHER')):<7} {source[:28]} > {target[:28]}  {int(item.get('length', 0))} B")
    lines.append("METADATA ONLY  //  NO PAYLOAD / DNS NAMES / PCAP STORAGE")
    return "\n".join(lines)


def _tool_version(name: str, arguments: list[str] | None = None) -> str:
    path = shutil.which(name)
    if not path:
        return "—"
    result = _run_readonly_command([path, *(arguments or ["--version"])], timeout=1.0)
    first = result.splitlines()[0] if result else "installed"
    return first[:52]


def collect_developer() -> str:
    tools = [
        ("GIT", "git", ["--version"]), ("PYTHON", "python3", ["--version"]),
        ("GCC", "gcc", ["--version"]), ("CLANG", "clang", ["--version"]),
        ("RUST", "rustc", ["--version"]), ("CARGO", "cargo", ["--version"]),
        ("GO", "go", ["version"]), ("NODE", "node", ["--version"]),
        ("NPM", "npm", ["--version"]), ("DENO", "deno", ["--version"]),
        ("GDB", "gdb", ["--version"]), ("STRACE", "strace", ["--version"]),
        ("BPFTRACE", "bpftrace", ["--version"]), ("BPFTool", "bpftool", ["version"]),
        ("PERF", "perf", ["--version"]), ("BTOP", "btop", ["--version"]),
        ("TMUX", "tmux", ["-V"]), ("TSHARK", "tshark", ["--version"]),
        ("ZEEK", "zeek", ["--version"]), ("BANDWHICH", "bandwhich", ["--version"]),
        ("CONTAINERS", "docker", ["--version"]), ("PODMAN", "podman", ["--version"]),
        ("KUBECTL", "kubectl", ["version", "--client"]),
    ]
    rows = []
    installed = 0
    for label, command, args in tools:
        version = _tool_version(command, args)
        if version != "—":
            installed += 1
        rows.append(f"{label:<11} {version}")
    container_state = []
    for command in ("docker", "podman"):
        executable = shutil.which(command)
        if not executable:
            continue
        output = _run_readonly_command([executable, "ps", "--format", "{{.Names}}"], timeout=1.0)
        if output:
            container_state.append(f"{command}:{len(output.splitlines())} running")
        else:
            container_state.append(f"{command}:daemon unavailable/empty")
    rows.extend(["", f"DEVELOPER TOOLS  {installed}/{len(tools)} detected",
                 "CONTAINERS  " + (", ".join(container_state) if container_state else "Docker/Podman not detected")])
    return "\n".join(rows)


def collect_events() -> str:
    failed = _run_readonly_command([
        "systemctl", "--failed", "--no-legend", "--plain", "--type=service"
    ], timeout=2.0)
    failed_rows = [line.strip() for line in failed.splitlines() if line.strip()]
    states = []
    for service in ("nftables", "ufw", "firewalld", "fail2ban", "apparmor"):
        state = _run_readonly_command(["systemctl", "is-active", service], timeout=0.8)
        states.append(f"{service}:{state or 'unknown'}")
    try:
        kernel_errors = _run_readonly_command([
            "journalctl", "-k", "-p", "err", "--since", "15 minutes ago",
            "-n", "5", "--no-pager", "-o", "cat"
        ], timeout=2.0)
    except Exception:
        kernel_errors = ""
    lines = [
        f"FAILED SYSTEM SERVICES  {len(failed_rows)}",
        *(row[:76] for row in failed_rows[:6]),
        "",
        "LOCAL SECURITY SERVICE STATE",
        "  ".join(states),
        "",
        "KERNEL ERRORS  LAST 15 MINUTES",
        *(row[:76] for row in (kernel_errors.splitlines()[-4:] if kernel_errors else ["No readable recent kernel error entries"])) ,
    ]
    return "\n".join(lines)


def collect_kernel() -> str:
    lines = [f"KERNEL  {os.uname().release}  ARCH {os.uname().machine}"]
    for resource in ("cpu", "memory", "io"):
        path = Path(f"/proc/pressure/{resource}")
        try:
            values = parse_pressure_text(path.read_text(encoding="ascii"))
        except OSError:
            values = {}
        label = "  ".join(f"{key.upper()} {value:.2f}" for key, value in values.items()) or "not exported"
        lines.append(f"PSI {resource.upper():<6} {label}")
    try:
        stat = Path("/proc/stat").read_text(encoding="ascii")
    except OSError:
        stat = ""
    for key in ("ctxt", "processes", "procs_running", "procs_blocked"):
        match = re.search(rf"^{key}\s+(\d+)", stat, re.MULTILINE)
        if match:
            lines.append(f"{key.upper():<15} {int(match.group(1)):,}")
    for name in ("bpftrace", "bpftool", "perf", "trace-cmd"):
        found = shutil.which(name)
        lines.append(f"{name:<15} {'AVAILABLE' if found else 'not installed'}")
    lines.append("Tracing is observational; no eBPF probes are attached automatically.")
    return "\n".join(lines)



def dashboard_cache_path() -> Path:
    return cache_home() / "flash-elliot-widgets" / "dashboard.json"


def render_cached_section(section: str) -> str:
    snapshot = read_json(dashboard_cache_path())
    sections = snapshot.get("sections", {})
    value = sections.get(section) if isinstance(sections, dict) else None
    if isinstance(value, str) and value.strip():
        return value
    age = time.time() - snapshot.get("updated_at", 0) if isinstance(snapshot.get("updated_at"), (int, float)) else float("inf")
    return "Shared telemetry cache starting..." if age > 30 else "Telemetry section warming up..."


def serve_dashboard_cache() -> int:
    """Collect telemetry concurrently with a bounded worker pool; panels read snapshots."""
    collectors = {
        "telemetry": (collect_telemetry, 3.0),
        "cores": (collect_cores, 3.0),
        "network": (collect_network, 3.0),
        "connections": (collect_connections, 6.0),
        "processes": (collect_processes, 6.0),
        "hardware": (collect_hardware, 12.0),
        "security": (collect_security, 20.0),
        "storage": (collect_storage, 8.0),
        "capture": (collect_capture, 2.0),
        "developer": (collect_developer, 120.0),
        "events": (collect_events, 20.0),
        "kernel": (collect_kernel, 6.0),
        "crypto": (collect_crypto, 300.0),
    }
    path = dashboard_cache_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    prior = read_json(path)
    prior_sections = prior.get("sections", {}) if isinstance(prior.get("sections"), dict) else {}
    cache: dict[str, str] = {
        name: value for name, value in prior_sections.items()
        if name in collectors and isinstance(value, str)
    }
    last_run: dict[str, float] = {}
    pending: dict[str, concurrent.futures.Future] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=4, thread_name_prefix="flash-widget") as executor:
        while True:
            now = time.monotonic()
            for name, (collector, interval) in collectors.items():
                if name in pending or now - last_run.get(name, float("-inf")) < interval:
                    continue
                pending[name] = executor.submit(collector)
                last_run[name] = now
            changed = False
            for name, future in list(pending.items()):
                if not future.done():
                    continue
                try:
                    value = future.result()
                    cache[name] = value if isinstance(value, str) else "Telemetry unavailable"
                except Exception as exc:
                    cache[name] = "Telemetry unavailable: " + type(exc).__name__
                del pending[name]
                changed = True
            if changed:
                try:
                    write_json_atomic(path, {
                        "schema": 1,
                        "updated_at": time.time(),
                        "sections": cache,
                    })
                except OSError:
                    pass
            time.sleep(0.5)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=APP_NAME)
    parser.add_argument("command", choices=("telemetry", "cores", "network", "connections", "processes", "hardware", "security", "storage", "crypto", "capture", "developer", "events", "kernel", "serve", "cache"), help="data block to render")
    parser.add_argument("section", nargs="?", help="section name when command is cache")
    args = parser.parse_args(argv)
    if args.command == "serve":
        try:
            return serve_dashboard_cache()
        except KeyboardInterrupt:
            return 0
    if args.command == "cache":
        if args.section not in ("telemetry", "cores", "network", "connections", "processes", "hardware", "security", "storage", "crypto", "capture", "developer", "events", "kernel"):
            parser.error("cache requires a valid section name")
        print(render_cached_section(args.section))
        return 0
    try:
        output = (collect_telemetry() if args.command == "telemetry" else
                  collect_cores() if args.command == "cores" else
                  collect_network() if args.command == "network" else
                  collect_connections() if args.command == "connections" else
                  collect_processes() if args.command == "processes" else
                  collect_hardware() if args.command == "hardware" else
                  collect_security() if args.command == "security" else
                  collect_storage() if args.command == "storage" else
                  collect_capture() if args.command == "capture" else
                  collect_developer() if args.command == "developer" else
                  collect_events() if args.command == "events" else
                  collect_kernel() if args.command == "kernel" else collect_crypto())
        print(output)
        return 0
    except Exception as exc:  # Keep a widget fault local; Conky should remain alive.
        print(f"Widget data unavailable: {type(exc).__name__}")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
