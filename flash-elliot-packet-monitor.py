#!/usr/bin/env python3
"""Local packet-metadata monitor for FLASH Elliot HUD.

TShark performs live dissection but stdout is restricted to explicit packet
header fields. No PCAP files, packet payloads, DNS names, credentials, or
application contents are written by this worker.
"""
from __future__ import annotations

import argparse
import collections
import fcntl
import ipaddress
import json
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

APP_NAME = "FLASH Elliot Packet Metadata Monitor"
FIELD_NAMES = (
    "frame.time_epoch", "frame.len", "frame.protocols",
    "ip.src", "ip.dst", "ipv6.src", "ipv6.dst",
    "tcp.srcport", "tcp.dstport", "udp.srcport", "udp.dstport",
    "tcp.flags", "dns.flags.response",
)
MAX_RECENT_EVENTS = 5000
DEFAULT_RETENTION_SECONDS = 3600
DEFAULT_STATE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "flash-elliot-widgets" / "packet-state.json"
DEFAULT_LOG = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "flash-elliot-widgets" / "packet-metadata.jsonl"
DEFAULT_LOCK = Path(os.environ.get("XDG_RUNTIME_DIR", Path.home() / ".cache" / "flash-elliot-widgets")) / f"flash-elliot-packet-monitor-{os.getuid()}.lock"


def build_tshark_command(interface: str, tshark: str = "tshark") -> list[str]:
    """Build a live capture that emits only selected header metadata."""
    if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,15}", interface):
        raise ValueError("invalid interface name")
    command = [tshark, "-l", "-n", "-p", "-s", "128", "-i", interface, "-T", "fields", "-E", "occurrence=f", "-E", "header=n", "-E", "quote=n"]
    for field in FIELD_NAMES:
        command.extend(("-e", field))
    return command


def _safe_int(value: str, minimum: int = 0, maximum: int = 2**31 - 1) -> int:
    try:
        result = int(value, 0)
    except (TypeError, ValueError):
        return minimum
    return max(minimum, min(maximum, result))


def _protocol_name(raw: str) -> str:
    tokens = {token.lower() for token in raw.split(":") if token}
    for key, label in (
        ("dns", "DNS"), ("tls", "TLS"), ("quic", "QUIC"), ("http2", "HTTP/2"),
        ("http", "HTTP"), ("ssh", "SSH"), ("dhcp", "DHCP"), ("arp", "ARP"),
        ("icmpv6", "ICMPv6"), ("icmp", "ICMP"), ("tcp", "TCP"), ("udp", "UDP"),
    ):
        if key in tokens:
            return label
    return next((token.upper()[:12] for token in raw.split(":") if token and token not in {"eth", "ethertype", "ip", "ipv6"}), "OTHER")


def parse_tshark_line(line: str) -> dict[str, Any] | None:
    """Parse one tab-separated TShark fields record; ignore malformed rows."""
    fields = line.rstrip("\r\n").split("\t")
    if len(fields) < len(FIELD_NAMES):
        fields.extend([""] * (len(FIELD_NAMES) - len(fields)))
    try:
        timestamp = float(fields[0])
        if not math.isfinite(timestamp):
            return None
    except (TypeError, ValueError):
        return None
    length = _safe_int(fields[1], 0, 2**24)
    src = fields[3] or fields[5]
    dst = fields[4] or fields[6]
    for address in (src, dst):
        if address:
            try:
                ipaddress.ip_address(address)
            except ValueError:
                return None
    sport = _safe_int(fields[7] or fields[9], 0, 65535)
    dport = _safe_int(fields[8] or fields[10], 0, 65535)
    protocols = fields[2]
    return {
        "timestamp": timestamp,
        "length": length,
        "protocol": _protocol_name(protocols),
        "src": src[:45],
        "dst": dst[:45],
        "sport": sport,
        "dport": dport,
        "tcp_flags": fields[11][:16],
        "dns_response": fields[12][:1] == "1" if fields[12] else False,
    }


def _peer_for(packet: dict[str, Any]) -> str:
    src, dst = packet.get("src", ""), packet.get("dst", "")
    if not src:
        return dst or "unknown"
    if not dst:
        return src
    try:
        src_ip, dst_ip = ipaddress.ip_address(src), ipaddress.ip_address(dst)
        if src_ip.is_global and not dst_ip.is_global:
            return src
        return dst
    except ValueError:
        return dst


class PacketAggregator:
    """Bounded in-memory packet/flow metadata aggregator."""

    def __init__(self, max_events: int = MAX_RECENT_EVENTS, retention_seconds: int = DEFAULT_RETENTION_SECONDS):
        self.max_events = max(1, min(int(max_events), 20000))
        self.retention_seconds = max(1, min(int(retention_seconds), 86400))
        self.events: collections.deque[dict[str, Any]] = collections.deque(maxlen=self.max_events)
        self.packets_total = 0
        self.bytes_total = 0
        self.protocol_totals: collections.Counter[str] = collections.Counter()
        self.dns_queries_total = 0
        self.dns_responses_total = 0
        self.rate_buckets: dict[int, list[int]] = {}
        self.started_at = time.time()

    def ingest(self, packet: dict[str, Any]) -> None:
        timestamp = float(packet.get("timestamp", 0.0))
        length = _safe_int(str(packet.get("length", 0)), 0, 2**24)
        if not math.isfinite(timestamp) or timestamp <= 0:
            return
        src, dst = str(packet.get("src", ""))[:45], str(packet.get("dst", ""))[:45]
        clean = {
            "timestamp": timestamp,
            "length": length,
            "protocol": str(packet.get("protocol", "OTHER"))[:12],
            "src": src,
            "dst": dst,
            "sport": _safe_int(str(packet.get("sport", 0)), 0, 65535),
            "dport": _safe_int(str(packet.get("dport", 0)), 0, 65535),
            "tcp_flags": str(packet.get("tcp_flags", ""))[:16],
            "dns_response": bool(packet.get("dns_response", False)),
        }
        self.events.append(clean)
        self.packets_total += 1
        self.bytes_total += length
        self.protocol_totals[clean["protocol"]] += 1
        if clean["protocol"] == "DNS":
            if clean["dns_response"]:
                self.dns_responses_total += 1
            else:
                self.dns_queries_total += 1
        rate_bucket = int(timestamp * 10)
        totals = self.rate_buckets.setdefault(rate_bucket, [0, 0])
        totals[0] += 1
        totals[1] += length
        if len(self.rate_buckets) > 300:
            oldest = rate_bucket - 200
            self.rate_buckets = {key: value for key, value in self.rate_buckets.items() if key >= oldest}

    def snapshot(self, now: float | None = None) -> dict[str, Any]:
        current = time.time() if now is None else float(now)
        cutoff = current - self.retention_seconds
        while self.events and (self.events[0]["timestamp"] < cutoff or len(self.events) > self.max_events):
            self.events.popleft()
        rate_cutoff = int((current - 1.0) * 10)
        rate_upper = int((current + 0.5) * 10)
        rate_values = [value for key, value in self.rate_buckets.items() if rate_cutoff <= key <= rate_upper]
        packets_per_second = sum(value[0] for value in rate_values)
        bytes_per_second = sum(value[1] for value in rate_values)
        peers: collections.Counter[str] = collections.Counter()
        flows: collections.Counter[str] = collections.Counter()
        for event in self.events:
            peer = _peer_for(event)
            peers[peer] += event["length"]
            source = f'{event["src"]}:{event["sport"]}' if event["src"] else "?"
            destination = f'{event["dst"]}:{event["dport"]}' if event["dst"] else "?"
            flows[f"{source} → {destination}"] += event["length"]
        age = max(0.001, current - self.started_at)
        return {
            "capturing": True,
            "packets_total": self.packets_total,
            "bytes_total": self.bytes_total,
            "packets_per_second": round(packets_per_second, 2),
            "bytes_per_second": round(bytes_per_second, 2),
            "dns_queries": self.dns_queries_total,
            "dns_responses": self.dns_responses_total,
            "elapsed_seconds": round(age, 1),
            "protocols": dict(self.protocol_totals.most_common(8)),
            "top_peers": [{"address": key, "bytes": value} for key, value in peers.most_common(6)],
            "top_flows": [{"flow": key, "bytes": value} for key, value in flows.most_common(6)],
            "recent_packets": list(reversed(list(self.events)[-8:])),
            "retained_events": len(self.events),
            "retention_seconds": self.retention_seconds,
            "capture_mode": "header metadata only; non-promiscuous; no payload storage",
        }


def write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        path.parent.chmod(0o700)
    except OSError:
        pass
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
    fd = os.open(temporary, flags, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, separators=(",", ":"), sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    except Exception:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def append_metadata(path: Path, packet: dict[str, Any], max_bytes: int = 2 * 1024 * 1024, backups: int = 2) -> None:
    """Persist only the explicit metadata allow-list in a size-bounded log."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    clean = {key: packet.get(key) for key in ("timestamp", "length", "protocol", "src", "dst", "sport", "dport", "tcp_flags", "dns_response")}
    encoded = (json.dumps(clean, separators=(",", ":"), sort_keys=True) + "\n").encode("utf-8")
    try:
        if path.exists() and path.stat().st_size + len(encoded) > max_bytes:
            for index in range(backups, 0, -1):
                source = path.with_name(path.name + (f".{index - 1}" if index > 1 else ""))
                destination = path.with_name(path.name + f".{index}")
                if source.exists():
                    if index == backups:
                        destination.unlink(missing_ok=True)
                    source.replace(destination)
        fd = os.open(path, os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o600)
        try:
            os.write(fd, encoded)
        finally:
            os.close(fd)
        os.chmod(path, 0o600)
    except OSError:
        # A full/readonly cache must not terminate packet observation.
        return


def choose_interface(requested: str) -> str:
    if requested != "auto":
        if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,15}", requested):
            raise ValueError("invalid interface name")
        if not (Path("/sys/class/net") / requested).exists():
            raise ValueError(f"interface does not exist: {requested}")
        return requested
    try:
        routes = Path("/proc/net/route").read_text(encoding="ascii")
    except OSError as exc:
        raise RuntimeError("cannot read default network route") from exc
    candidates: list[tuple[int, str]] = []
    for line in routes.splitlines()[1:]:
        fields = line.split()
        if len(fields) < 7 or fields[1] != "00000000" or fields[0] == "lo":
            continue
        try:
            flags, metric = int(fields[3], 16), int(fields[6])
        except ValueError:
            continue
        if flags & 1 and (Path("/sys/class/net") / fields[0]).exists():
            candidates.append((metric, fields[0]))
    if not candidates:
        return "any"
    return min(candidates)[1]


def run_capture(interface: str, tshark: str, state_path: Path, log_path: Path, retention: int) -> int:
    aggregator = PacketAggregator(retention_seconds=retention)
    state_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    command = build_tshark_command(interface, tshark)
    try:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", bufsize=1)
    except OSError as exc:
        write_json_atomic(state_path, {"capturing": False, "error": str(exc)[:180], "interface": interface})
        return 2
    write_json_atomic(state_path, {"capturing": True, "interface": interface, "capture_mode": "header metadata only; non-promiscuous; no payload storage"})
    last_write = 0.0
    try:
        assert process.stdout is not None
        for line in process.stdout:
            packet = parse_tshark_line(line)
            if packet is None:
                continue
            aggregator.ingest(packet)
            append_metadata(log_path, packet)
            now = time.time()
            if now - last_write >= 1.0:
                state = aggregator.snapshot(now)
                state["interface"] = interface
                write_json_atomic(state_path, state)
                last_write = now
            if process.poll() is not None:
                break
    except KeyboardInterrupt:
        pass
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=2)
        final_state = aggregator.snapshot()
        final_state.update({"capturing": False, "interface": interface, "last_exit_code": process.returncode})
        write_json_atomic(state_path, final_state)
    return 0 if process.returncode in (0, -15) else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=APP_NAME)
    parser.add_argument("--interface", default="auto", help="local interface name or auto (default route)")
    parser.add_argument("--tshark", default="tshark", help="TShark executable path")
    parser.add_argument("--state", type=Path, default=DEFAULT_STATE, help="private state JSON output path")
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG, help="bounded metadata-only JSONL log")
    parser.add_argument("--retention", type=int, default=DEFAULT_RETENTION_SECONDS, help="in-memory event retention (60–86400 seconds)")
    parser.add_argument("--lock", type=Path, default=DEFAULT_LOCK, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if not shutil.which(args.tshark):
        print("TShark is not installed; install the tshark package.", file=sys.stderr)
        return 2
    try:
        interface = choose_interface(args.interface)
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"Capture interface unavailable: {exc}", file=sys.stderr)
        return 2
    args.lock.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock_fd = os.open(args.lock, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("Packet metadata monitor is already running.", file=sys.stderr)
            return 0
        return run_capture(interface, args.tshark, args.state, args.log, max(60, min(86400, args.retention)))
    finally:
        os.close(lock_fd)


if __name__ == "__main__":
    raise SystemExit(main())
