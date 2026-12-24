#!/usr/bin/env python3
# FLASH_QOS_SCHEDULER_V1
"""Offline, autonomous Linux QoS scheduler for Kali/Debian-family systems.

The local reasoning engine is a bounded, explainable policy model. It has no
network/API client, model download, telemetry upload, or arbitrary command path.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
from typing import Any, Mapping, Sequence

SCRIPT_MARKER = "FLASH_QOS_SCHEDULER_V1"
SERVICE_MARKER = "FLASH_QOS_SCHEDULER_SERVICE_V1"
STATE_DIR = Path("/var/lib/flash-qos-scheduler")
STATE_FILE = STATE_DIR / "state.json"
CONFIG_FILE = Path("/etc/default/flash-qos-scheduler")
CONFIG_KEYS = {
    "FLASH_QOS_UPLOAD_KBIT", "FLASH_QOS_DOWNLOAD_KBIT",
    "FLASH_QOS_ENABLE_DOWNLOAD", "FLASH_QOS_POLL_INTERVAL",
    "FLASH_QOS_PROBE_INTERVAL", "FLASH_QOS_PROBE_HOST",
}
IFB_NAME = "flashqos0"
QDISC_HANDLE = "7e57:"  # Stable FLASH marker for ownership verification.
SAFE_DEFAULT_QDISCS = {("noqueue", "0:"), ("fq_codel", "0:")}
MODES = {"interactive", "balanced", "bulk", "idle"}
INTERACTIVE_RATE_BPS = 256_000
BULK_RATE_BPS = 1_500_000
LATENCY_PRESSURE_MS = 80.0
BACKLOG_PRESSURE_BYTES = 256 * 1024
IFNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{1,15}$")
LATENCY_RE = re.compile(r"time[=<]([0-9]+(?:\.[0-9]+)?)\s*ms", re.IGNORECASE)
BACKLOG_RE = re.compile(r"backlog\s+([0-9]+)([KMG]?b)", re.IGNORECASE)


@dataclass(frozen=True)
class QoSDecision:
    mode: str
    confidence: float
    reasons: tuple[str, ...]


class QoSPolicyEngine:
    """Small, deterministic local model for selecting a safe QoS profile."""

    def decide(
        self,
        tx_bps: float,
        rx_bps: float,
        latency_ms: float | None,
        backlog_bytes: int,
    ) -> QoSDecision:
        rate = max(0.0, tx_bps, rx_bps)
        backlog = max(0, int(backlog_bytes))
        reasons: list[str] = []
        latency_pressure = latency_ms is not None and latency_ms >= LATENCY_PRESSURE_MS
        queue_pressure = backlog >= BACKLOG_PRESSURE_BYTES
        traffic_present = rate >= INTERACTIVE_RATE_BPS

        if queue_pressure or (latency_pressure and (traffic_present or backlog >= 64 * 1024)):
            mode = "interactive"
            if latency_pressure:
                reasons.append(f"probe latency is elevated ({latency_ms:.1f} ms)")
            if queue_pressure:
                reasons.append(f"qdisc backlog is elevated ({backlog} bytes)")
            if not reasons:
                reasons.append("queue pressure indicates latency-sensitive scheduling")
            confidence = 0.90 if queue_pressure and latency_pressure else 0.82
        elif rate >= BULK_RATE_BPS:
            mode = "bulk"
            reasons.append(f"measured interface throughput is high ({rate:.0f} bytes/s)")
            if latency_ms is not None:
                reasons.append(f"probe latency is {latency_ms:.1f} ms")
            confidence = min(0.97, 0.72 + rate / (BULK_RATE_BPS * 20))
        elif rate >= INTERACTIVE_RATE_BPS:
            mode = "balanced"
            reasons.append(f"moderate traffic observed ({rate:.0f} bytes/s)")
            confidence = 0.70
        else:
            mode = "idle"
            reasons.append("traffic is below the active-transfer threshold")
            confidence = 0.76

        return QoSDecision(mode, max(0.0, min(1.0, confidence)), tuple(reasons))


class ModeHysteresis:
    """Require repeated evidence before changing the active policy."""

    def __init__(self, initial_mode: str = "balanced", confirmations: int = 2):
        if initial_mode not in MODES or confirmations < 1:
            raise ValueError("Invalid hysteresis configuration.")
        self.current_mode = initial_mode
        self.confirmations = confirmations
        self.pending_mode: str | None = None
        self.pending_count = 0

    def update(self, candidate: str) -> str:
        if candidate not in MODES:
            raise ValueError(f"Unknown QoS mode: {candidate}")
        if candidate == self.current_mode:
            self.pending_mode = None
            self.pending_count = 0
            return self.current_mode
        if candidate == self.pending_mode:
            self.pending_count += 1
        else:
            self.pending_mode = candidate
            self.pending_count = 1
        if self.pending_count >= self.confirmations:
            self.current_mode = candidate
            self.pending_mode = None
            self.pending_count = 0
        return self.current_mode



def parse_environment_file(contents: str) -> dict[str, str]:
    """Parse only FLASH's simple KEY=value config entries; never execute a shell."""
    values: dict[str, str] = {}
    for number, line in enumerate(contents.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        key, separator, raw_value = stripped.partition("=")
        key = key.strip()
        if not separator or key not in CONFIG_KEYS:
            continue
        value = raw_value.strip()
        if value.startswith(("'", "\"")):
            quote = value[0]
            if len(value) < 2 or not value.endswith(quote):
                raise ValueError(f"Unmatched quote in QoS config line {number}.")
            value = value[1:-1]
        elif value.endswith(("'", "\"")):
            raise ValueError(f"Unmatched quote in QoS config line {number}.")
        values[key] = value
    return values


def load_runtime_environment() -> dict[str, str]:
    values: dict[str, str] = {}
    if CONFIG_FILE.is_symlink():
        raise RuntimeError("Refusing to read a symbolic-link QoS configuration.")
    if CONFIG_FILE.exists():
        if not CONFIG_FILE.is_file():
            raise RuntimeError("QoS configuration is not a regular file.")
        mode = CONFIG_FILE.stat().st_mode
        if mode & 0o022:
            raise RuntimeError("QoS configuration must not be group/world writable.")
        values.update(parse_environment_file(CONFIG_FILE.read_text(encoding="utf-8")))
    values.update(os.environ)
    return values


@dataclass(frozen=True)
class QoSConfig:
    upload_kbit: int | None = None
    download_kbit: int | None = None
    enable_download: bool = False
    poll_interval: int = 5
    probe_interval: int = 15
    probe_host: str = "1.1.1.1"

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "QoSConfig":
        values = os.environ if env is None else env

        def rate(name: str) -> int | None:
            raw = values.get(name, "0").strip()
            try:
                value = int(raw, 10)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"{name} must be an integer in kbit/s.") from exc
            if value == 0:
                return None
            if not 1 <= value <= 10_000_000:
                raise ValueError(f"{name} must be 0 (automatic/unlimited) or 1..10000000 kbit/s.")
            return value

        def integer(name: str, default: int, low: int, high: int) -> int:
            try:
                value = int(values.get(name, str(default)), 10)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"{name} must be an integer.") from exc
            if not low <= value <= high:
                raise ValueError(f"{name} must be between {low} and {high}.")
            return value

        upload = rate("FLASH_QOS_UPLOAD_KBIT")
        download = rate("FLASH_QOS_DOWNLOAD_KBIT")
        enabled_raw = values.get("FLASH_QOS_ENABLE_DOWNLOAD", "0").strip().lower()
        if enabled_raw not in {"0", "1", "false", "true", "no", "yes"}:
            raise ValueError("FLASH_QOS_ENABLE_DOWNLOAD must be 0 or 1.")
        enabled = enabled_raw in {"1", "true", "yes"}
        # A missing download rate selects CAKE's native autorate-ingress mode.
        host = values.get("FLASH_QOS_PROBE_HOST", "1.1.1.1").strip()
        if not host or len(host) > 253 or not re.fullmatch(r"[A-Za-z0-9_.:-]+", host):
            raise ValueError("FLASH_QOS_PROBE_HOST is not a valid host/IP token.")
        return cls(
            upload_kbit=upload,
            download_kbit=download,
            enable_download=enabled,
            poll_interval=integer("FLASH_QOS_POLL_INTERVAL", 5, 2, 60),
            probe_interval=integer("FLASH_QOS_PROBE_INTERVAL", 15, 5, 300),
            probe_host=host,
        )


def validate_interface_name(name: str) -> str:
    if not isinstance(name, str) or not IFNAME_RE.fullmatch(name):
        raise ValueError("Invalid Linux network interface name.")
    return name


def detect_default_interface(routes: Sequence[Mapping[str, Any]]) -> str | None:
    candidates: list[tuple[int, int, str]] = []
    for index, route in enumerate(routes):
        if route.get("dst", "default") not in {"default", "0.0.0.0/0", "::/0"}:
            continue
        dev = route.get("dev")
        if not isinstance(dev, str) or not IFNAME_RE.fullmatch(dev):
            continue
        try:
            metric = int(route.get("metric", 0) or 0)
        except (TypeError, ValueError):
            metric = 0
        candidates.append((metric, index, dev))
    return min(candidates)[2] if candidates else None


def _mode_args(mode: str, download: bool = False) -> list[str]:
    if mode not in MODES:
        raise ValueError(f"Unknown QoS mode: {mode}")
    diffserv = "diffserv4" if mode in {"interactive", "balanced"} else "besteffort"
    args = [diffserv, "nat", "dual-dsthost" if download else "dual-srchost"]
    if not download:
        args.append("ack-filter")
    return args


def build_egress_cake_command(interface: str, mode: str, upload_kbit: int | None) -> list[str]:
    interface = validate_interface_name(interface)
    if upload_kbit is not None and (isinstance(upload_kbit, bool) or not 1 <= upload_kbit <= 10_000_000):
        raise ValueError("Upload shaping rate must be 1..10000000 kbit/s.")
    command = ["tc", "qdisc", "replace", "dev", interface, "root", "handle", QDISC_HANDLE, "cake"]
    if upload_kbit is not None:
        command += ["bandwidth", f"{upload_kbit}kbit"]
    command += _mode_args(mode, download=False)
    return command


def build_ifb_cake_command(ifb: str, download_kbit: int | None, mode: str) -> list[str]:
    ifb = validate_interface_name(ifb)
    if download_kbit is not None and (
        isinstance(download_kbit, bool) or not 1 <= download_kbit <= 10_000_000
    ):
        raise ValueError("Download shaping rate must be 1..10000000 kbit/s.")
    shaper = ["autorate-ingress"] if download_kbit is None else ["bandwidth", f"{download_kbit}kbit"]
    return [
        "tc", "qdisc", "replace", "dev", ifb, "root", "handle", QDISC_HANDLE, "cake",
        *shaper,
        *_mode_args(mode, download=True),
        "ingress",
    ]


def parse_interface_counters(line: str) -> tuple[int, int] | None:
    if ":" not in line:
        return None
    _, raw = line.split(":", 1)
    fields = raw.split()
    if len(fields) < 9:
        return None
    try:
        return int(fields[0]), int(fields[8])
    except ValueError:
        return None


def read_interface_counters(interface: str) -> tuple[int, int] | None:
    try:
        for line in Path("/proc/net/dev").read_text(encoding="ascii").splitlines():
            if ":" not in line:
                continue
            name = line.split(":", 1)[0].strip()
            if name == interface:
                return parse_interface_counters(line)
    except OSError:
        return None
    return None


def run_command(command: Sequence[str], timeout: float = 5.0) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        list(command), capture_output=True, text=True, timeout=timeout, check=False
    )


def parse_root_qdisc_details(output: str) -> tuple[str, str] | None:
    for line in output.splitlines():
        match = re.match(r"^qdisc\s+([A-Za-z0-9_-]+)\s+(\S+):\s+root(?:\s|$)", line.strip())
        if match:
            return match.group(1), match.group(2) + ":"
    return None


def detect_root_qdisc_details(interface: str) -> tuple[str, str] | None:
    result = run_command(["tc", "qdisc", "show", "dev", validate_interface_name(interface)])
    if result.returncode:
        return None
    return parse_root_qdisc_details(result.stdout)


def detect_root_qdisc(interface: str) -> str | None:
    details = detect_root_qdisc_details(interface)
    return details[0] if details else None


def is_flash_qdisc(interface: str, kind: str = "cake") -> bool:
    return detect_root_qdisc_details(interface) == (kind, QDISC_HANDLE)


def is_supported_default_qdisc(interface: str) -> bool:
    """Only take over the kernel's unconfigured default root qdisc identities."""
    return detect_root_qdisc_details(interface) in SAFE_DEFAULT_QDISCS


def read_backlog(interface: str) -> int:
    result = run_command(["tc", "-s", "qdisc", "show", "dev", validate_interface_name(interface)])
    if result.returncode:
        return 0
    total = 0
    multiplier = {"b": 1, "kb": 1024, "mb": 1024 ** 2, "gb": 1024 ** 3}
    for match in BACKLOG_RE.finditer(result.stdout):
        total += int(match.group(1)) * multiplier[match.group(2).lower()]
    return total


def probe_latency(host: str) -> float | None:
    try:
        result = run_command(["ping", "-n", "-c", "1", "-W", "1", host], timeout=3.0)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode:
        return None
    match = LATENCY_RE.search(result.stdout)
    return float(match.group(1)) if match else None


def _safe_state_read(path: Path) -> dict[str, Any]:
    if path.parent.is_symlink():
        raise RuntimeError(f"Refusing to read state through symbolic-link directory: {path.parent}")
    if path.is_symlink():
        raise RuntimeError(f"Refusing to read symbolic-link state file: {path}")
    if not path.exists():
        return {}
    if not path.is_file():
        raise RuntimeError(f"QoS state path is not a regular file: {path}")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Cannot read QoS state: {exc}") from exc
    if not isinstance(value, dict) or value.get("marker") != SCRIPT_MARKER:
        raise RuntimeError("QoS state identity check failed; refusing to alter network queues.")
    return value


class QoSService:
    def __init__(self, config: QoSConfig):
        self.config = config
        self.engine = QoSPolicyEngine()
        self.hysteresis = ModeHysteresis()
        self.mode = self.hysteresis.current_mode
        self.interface: str | None = None
        self.observed_interface: str | None = None
        self.egress_owned = False
        self.egress_kind: str | None = None
        self.baseline_qdisc: str | None = None
        self.download_owned = False
        self.last_probe = 0.0
        self.last_latency: float | None = None
        self.last_ownership_retry = 0.0
        self.last_counters: tuple[int, int] | None = None
        self.running = True
        self.state = _safe_state_read(STATE_FILE)

    @staticmethod
    def _run(command: Sequence[str], timeout: float = 8.0) -> subprocess.CompletedProcess[str]:
        result = run_command(command, timeout=timeout)
        if result.returncode:
            detail = (result.stderr or result.stdout or "command failed").strip()
            raise RuntimeError(f"{' '.join(command)}: {detail}")
        return result

    def _save_state(self) -> None:
        STATE_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
        if STATE_DIR.is_symlink():
            raise RuntimeError("Refusing to write through a symbolic-link state directory.")
        payload = {
            "marker": SCRIPT_MARKER,
            "interface": self.interface,
            "egress_owned": self.egress_owned,
            "egress_kind": self.egress_kind,
            "baseline_qdisc": self.baseline_qdisc,
            "download_owned": self.download_owned,
            "ifb": IFB_NAME if self.download_owned else None,
            "mode": self.mode,
        }
        temporary = STATE_DIR / ".state.json.tmp"
        if temporary.is_symlink():
            raise RuntimeError("Refusing to replace a symbolic-link temporary state file.")
        temporary.write_text(json.dumps(payload, sort_keys=True) + "\n", encoding="utf-8")
        os.chmod(temporary, 0o600)
        os.replace(temporary, STATE_FILE)
        self.state = payload

    def _detect_interface(self) -> str | None:
        try:
            result = self._run(["ip", "-j", "route", "show", "default"])
            routes = json.loads(result.stdout)
            if isinstance(routes, list):
                return detect_default_interface(routes)
        except (RuntimeError, json.JSONDecodeError, TypeError):
            pass
        try:
            result = self._run(["ip", "route", "show", "default"])
        except RuntimeError:
            return None
        for line in result.stdout.splitlines():
            match = re.search(r"(?:^|\s)dev\s+(\S+)", line)
            if match and IFNAME_RE.fullmatch(match.group(1)):
                return match.group(1)
        return None

    def _current_root(self, interface: str) -> str | None:
        return detect_root_qdisc(interface)

    def _apply_egress(self, mode: str) -> None:
        if not self.egress_owned or not self.interface:
            return
        if self.egress_kind == "cake":
            if not is_flash_qdisc(self.interface, "cake"):
                self.egress_owned = False
                self.egress_kind = None
                print("[FLASH][QOS][WARN] Egress qdisc changed externally; relinquishing control.", flush=True)
                self._save_state()
                return
            self._run(build_egress_cake_command(self.interface, mode, self.config.upload_kbit))
        # fq_codel fallback is intentionally left in place; it has no mode-specific knobs.

    def _setup_egress(self, interface: str) -> bool:
        current = self._current_root(interface)
        if self.state.get("interface") == interface and self.state.get("egress_owned"):
            expected = self.state.get("egress_kind")
            if ((expected == "cake" and is_flash_qdisc(interface, "cake")) or
                    (expected == "fq_codel" and is_flash_qdisc(interface, "fq_codel"))):
                self.interface = interface
                self.egress_owned = True
                self.egress_kind = expected
                self.baseline_qdisc = self.state.get("baseline_qdisc")
                self._apply_egress(self.mode)
                return True
            print("[FLASH][QOS][WARN] Saved queue ownership no longer matches the live qdisc; not taking it over.", flush=True)
            return False
        if not is_supported_default_qdisc(interface):
            print(f"[FLASH][QOS][INFO] Preserving existing root qdisc '{current or 'unknown'}' on {interface}.", flush=True)
            return False

        self.interface = interface
        self.baseline_qdisc = current
        try:
            self._run(build_egress_cake_command(interface, self.mode, self.config.upload_kbit))
            self.egress_kind = "cake"
        except RuntimeError as exc:
            if self.config.upload_kbit is not None:
                print(f"[FLASH][QOS][WARN] CAKE upload shaping unavailable; preserving the existing qdisc: {exc}", flush=True)
                self.interface = None
                self.baseline_qdisc = None
                return False
            try:
                self._run(["tc", "qdisc", "replace", "dev", interface, "root", "handle", QDISC_HANDLE, "fq_codel"])
                self.egress_kind = "fq_codel"
                print("[FLASH][QOS][WARN] sch_cake unavailable; using fq_codel without bandwidth shaping.", flush=True)
            except RuntimeError as fallback_exc:
                print(f"[FLASH][QOS][WARN] Could not configure a safe qdisc: {fallback_exc}", flush=True)
                self.interface = None
                self.baseline_qdisc = None
                return False
        self.egress_owned = True
        self._save_state()
        print(f"[FLASH][QOS] Managing upload queue on {interface} with {self.egress_kind}.", flush=True)
        return True

    def _setup_download(self, interface: str) -> None:
        if not self.config.enable_download:
            return
        if self.state.get("interface") == interface and self.state.get("download_owned"):
            filter_result = run_command(["tc", "filter", "show", "dev", interface, "parent", "ffff:"])
            if (filter_result.returncode == 0 and IFB_NAME in filter_result.stdout and "mirred" in filter_result.stdout
                    and "49152" in filter_result.stdout and is_flash_qdisc(IFB_NAME, "cake")):
                self.download_owned = True
                self._apply_download(self.mode)
                return
            print("[FLASH][QOS][WARN] Saved IFB ownership is not present in the live filter; skipping download shaping.", flush=True)
            return

        existing_ifb = run_command(["ip", "link", "show", "dev", IFB_NAME])
        if existing_ifb.returncode == 0:
            print(f"[FLASH][QOS][WARN] {IFB_NAME} already exists and is not owned by FLASH; preserving it.", flush=True)
            return
        qdisc_result = run_command(["tc", "qdisc", "show", "dev", interface])
        if qdisc_result.returncode or re.search(r"^qdisc\s+(?:ingress|clsact)\b", qdisc_result.stdout, re.MULTILINE):
            print("[FLASH][QOS][INFO] An ingress/clsact qdisc already exists; preserving it and skipping download shaping.", flush=True)
            return

        created_ifb = False
        ingress_added = False
        try:
            self._run(["ip", "link", "add", "name", IFB_NAME, "type", "ifb"])
            created_ifb = True
            self._run(["ip", "link", "set", "dev", IFB_NAME, "up"])
            self._run(build_ifb_cake_command(IFB_NAME, self.config.download_kbit, self.mode))
            self._run(["tc", "qdisc", "add", "dev", interface, "handle", "ffff:", "ingress"])
            ingress_added = True
            self._run([
                "tc", "filter", "add", "dev", interface, "parent", "ffff:",
                "protocol", "all", "pref", "49152", "u32", "match", "u32", "0", "0",
                "action", "mirred", "egress", "redirect", "dev", IFB_NAME,
            ])
        except RuntimeError as exc:
            keep_ifb = False
            if ingress_added:
                filters = run_command(["tc", "filter", "show", "dev", interface, "parent", "ffff:"])
                if filters.returncode == 0 and not filters.stdout.strip():
                    delete_ingress = run_command(["tc", "qdisc", "del", "dev", interface, "ingress"])
                    if delete_ingress.returncode:
                        keep_ifb = True
                        print("[FLASH][QOS][WARN] Could not verify ingress-qdisc removal; preserving the IFB for recovery.", flush=True)
                elif filters.returncode == 0 and IFB_NAME in filters.stdout:
                    keep_ifb = True
                    print("[FLASH][QOS][WARN] An ingress filter now references flashqos0; preserving the IFB.", flush=True)
                elif filters.returncode != 0:
                    keep_ifb = True
                    print("[FLASH][QOS][WARN] Cannot inspect ingress filters after setup failure; preserving the IFB to avoid a dangling redirect.", flush=True)
                else:
                    print("[FLASH][QOS][WARN] Other ingress filters remain; preserving the ingress qdisc.", flush=True)
            if created_ifb and not keep_ifb:
                run_command(["ip", "link", "del", "dev", IFB_NAME])
            print(f"[FLASH][QOS][WARN] Download shaping was not activated; upload QoS remains available: {exc}", flush=True)
            return
        self.download_owned = True
        self._save_state()
        print(f"[FLASH][QOS] Managing download queue on {interface} via {IFB_NAME}.", flush=True)

    def _apply_download(self, mode: str) -> None:
        if not self.download_owned or not self.config.enable_download:
            return
        if not self.interface:
            return
        result = run_command(["tc", "filter", "show", "dev", self.interface, "parent", "ffff:"])
        if (result.returncode or IFB_NAME not in result.stdout or "mirred" not in result.stdout or "49152" not in result.stdout
                or not is_flash_qdisc(IFB_NAME, "cake")):
            self.download_owned = False
            print("[FLASH][QOS][WARN] Download redirect changed externally; relinquishing control.", flush=True)
            self._save_state()
            return
        self._run(build_ifb_cake_command(IFB_NAME, self.config.download_kbit, mode))

    def _restore_download(self, interface: str | None) -> None:
        if not self.download_owned:
            return
        if not interface:
            raise RuntimeError("FLASH owns download shaping but the saved interface is missing; preserving recovery state.")
        validate_interface_name(interface)
        result = run_command(["tc", "filter", "show", "dev", interface, "parent", "ffff:"])
        if result.returncode:
            detail = (result.stderr or result.stdout or "tc filter show failed").strip()
            raise RuntimeError(f"Cannot verify the FLASH ingress filter on {interface}: {detail}")
        if not (
            IFB_NAME in result.stdout and "mirred" in result.stdout
            and "49152" in result.stdout and is_flash_qdisc(IFB_NAME, "cake")
        ):
            print("[FLASH][QOS][WARN] Download redirect ownership changed; preserving the live network configuration.", flush=True)
            self.download_owned = False
            self._save_state()
            return

        self._run(["tc", "filter", "del", "dev", interface, "parent", "ffff:", "protocol", "all", "pref", "49152", "u32"])
        remaining = self._run(["tc", "filter", "show", "dev", interface, "parent", "ffff:"])
        if remaining.stdout.strip():
            print("[FLASH][QOS][WARN] Other ingress filters remain; preserving the ingress qdisc and IFB for safety.", flush=True)
            self.download_owned = False
            self._save_state()
            return
        self._run(["tc", "qdisc", "del", "dev", interface, "ingress"])
        self._run(["ip", "link", "del", "dev", IFB_NAME])
        self.download_owned = False
        self._save_state()

    def _restore_egress(self, interface: str | None) -> None:
        if not self.egress_owned:
            return
        if not interface:
            raise RuntimeError("FLASH owns upload queue management but the saved interface is missing; preserving recovery state.")
        validate_interface_name(interface)
        if self.egress_kind not in {"cake", "fq_codel"}:
            raise RuntimeError("Saved FLASH egress qdisc identity is invalid; preserving recovery state.")
        if not is_flash_qdisc(interface, self.egress_kind):
            print(f"[FLASH][QOS][WARN] Egress qdisc on {interface} changed externally; leaving it untouched.", flush=True)
            self.egress_owned = False
            self.egress_kind = None
            self._save_state()
            return
        if self.baseline_qdisc not in {"fq_codel", "noqueue"}:
            raise RuntimeError("Saved baseline qdisc is invalid; preserving recovery state.")
        self._run(["tc", "qdisc", "del", "dev", interface, "root"])
        restored = self._current_root(interface)
        if restored != self.baseline_qdisc:
            self._run(["tc", "qdisc", "replace", "dev", interface, "root", self.baseline_qdisc])
            restored = self._current_root(interface)
            if restored != self.baseline_qdisc:
                raise RuntimeError(f"Failed to verify restoration of {self.baseline_qdisc} on {interface}.")
        self.egress_owned = False
        self.egress_kind = None
        self._save_state()

    def restore(self) -> None:
        interface = self.state.get("interface") or self.interface
        egress_owned = bool(self.state.get("egress_owned"))
        download_owned = bool(self.state.get("download_owned"))
        if (egress_owned or download_owned) and not interface:
            raise RuntimeError("FLASH recovery state owns network queues but has no saved interface; preserving recovery state.")
        if interface and not IFNAME_RE.fullmatch(str(interface)):
            raise RuntimeError("Saved interface identity is invalid; preserving recovery state.")
        self.interface = str(interface) if interface else None
        self.egress_owned = egress_owned
        self.egress_kind = self.state.get("egress_kind")
        self.baseline_qdisc = self.state.get("baseline_qdisc")
        self.download_owned = download_owned
        self._restore_download(self.interface)
        self._restore_egress(self.interface)
        if self.download_owned or self.egress_owned:
            raise RuntimeError("FLASH network ownership remains active; recovery state has been preserved.")
        if STATE_DIR.is_symlink() or STATE_FILE.is_symlink():
            raise RuntimeError("Refusing to delete recovery state through a symbolic link.")
        if STATE_FILE.exists():
            STATE_FILE.unlink()
        print("[FLASH][QOS] FLASH-managed queue disciplines have been restored/removed.", flush=True)

    def _sample(self, interface: str) -> tuple[float, float]:
        current = read_interface_counters(interface)
        if current is None:
            self.last_counters = None
            return 0.0, 0.0
        previous = self.last_counters
        self.last_counters = current
        if previous is None:
            return 0.0, 0.0
        return (
            max(0, current[1] - previous[1]) / self.config.poll_interval,
            max(0, current[0] - previous[0]) / self.config.poll_interval,
        )

    def _latency(self) -> float | None:
        now = time.monotonic()
        if now - self.last_probe >= self.config.probe_interval:
            self.last_probe = now
            self.last_latency = probe_latency(self.config.probe_host)
        return self.last_latency

    def run_forever(self) -> None:
        print("[FLASH][QOS] Offline autonomous scheduler starting.", flush=True)
        while self.running:
            interface = self._detect_interface()
            if interface != self.observed_interface:
                if self.interface:
                    old_interface = self.interface
                    self._restore_download(old_interface)
                    self._restore_egress(old_interface)
                    # Persist the relinquished state so a later route back to
                    # this interface can safely acquire its default qdisc.
                    self._save_state()
                self.interface = None
                self.observed_interface = interface
                self.egress_owned = False
                self.download_owned = False
                self.last_counters = None
                if interface:
                    saved_download_owned = (
                        self.state.get("interface") == interface
                        and bool(self.state.get("download_owned"))
                    )
                    self._setup_egress(interface)
                    if self.egress_owned and self.config.enable_download:
                        self._setup_download(interface)
                    elif saved_download_owned:
                        # Recover a stale FLASH IFB redirect after a crash or
                        # when the administrator has disabled download shaping.
                        self.interface = interface
                        self.download_owned = True
                        self._restore_download(interface)
                        self._save_state()
                else:
                    print("[FLASH][QOS][INFO] No default-route interface is available.", flush=True)

            # Retry ownership only when an unmanaged interface later returns
            # to a known safe default qdisc; never take over a custom qdisc.
            if (interface and interface == self.observed_interface and not self.egress_owned
                    and time.monotonic() - self.last_ownership_retry >= 30):
                self.last_ownership_retry = time.monotonic()
                if is_supported_default_qdisc(interface):
                    self.interface = None
                    if self._setup_egress(interface):
                        self._setup_download(interface)

            if self.interface and self.egress_owned:
                tx_bps, rx_bps = self._sample(self.interface)
                latency = self._latency()
                backlog = read_backlog(self.interface)
                decision = self.engine.decide(tx_bps, rx_bps, latency, backlog)
                previous = self.mode
                self.mode = self.hysteresis.update(decision.mode)
                if self.mode != previous:
                    try:
                        self._apply_egress(self.mode)
                        self._apply_download(self.mode)
                        self._save_state()
                        print(
                            f"[FLASH][QOS] mode={self.mode} confidence={decision.confidence:.2f} "
                            f"tx={tx_bps:.0f}B/s rx={rx_bps:.0f}B/s latency={latency}ms "
                            f"backlog={backlog}B; {'; '.join(decision.reasons)}",
                            flush=True,
                        )
                    except RuntimeError as exc:
                        print(f"[FLASH][QOS][WARN] Policy update failed without changing other network settings: {exc}", flush=True)
            # Check the stop flag once per second so SIGTERM can restore qdiscs
            # promptly even when the sampling interval is configured to 60s.
            for _ in range(self.config.poll_interval):
                if not self.running:
                    break
                time.sleep(1)

        if self.interface:
            self._restore_download(self.interface)
            self._restore_egress(self.interface)
        if STATE_FILE.exists() and not STATE_FILE.is_symlink():
            STATE_FILE.unlink()

    def stop(self, *_: Any) -> None:
        self.running = False


def show_status() -> int:
    config = QoSConfig.from_env(load_runtime_environment())
    print("FLASH Autonomous Network QoS Scheduler")
    print(f"Upload cap: {config.upload_kbit or 'unlimited'} kbit/s")
    print(f"Download shaping: {'enabled' if config.enable_download else 'disabled (safe default)'}")
    if config.enable_download:
        download_mode = f"{config.download_kbit} kbit/s fixed" if config.download_kbit else "CAKE autorate-ingress"
        print(f"Download mode: {download_mode}")
    try:
        routes = json.loads(run_command(["ip", "-j", "route", "show", "default"]).stdout)
    except (json.JSONDecodeError, OSError):
        routes = []
    interface = detect_default_interface(routes if isinstance(routes, list) else [])
    print(f"Default interface: {interface or 'not detected'}")
    if interface:
        print(f"Root qdisc: {detect_root_qdisc(interface) or 'unavailable'}")
        print(f"Backlog: {read_backlog(interface)} bytes")
    try:
        state = _safe_state_read(STATE_FILE)
        print(f"FLASH ownership state: {'active' if state.get('egress_owned') else 'not active'}")
        if state.get("interface"):
            print(f"Managed interface: {state['interface']}")
        if state.get("mode"):
            print(f"Last mode: {state['mode']}")
    except RuntimeError as exc:
        print(f"State warning: {exc}")
        return 1
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FLASH offline autonomous network QoS scheduler")
    parser.add_argument("command", choices=("daemon", "status", "restore"), nargs="?", default="status")
    args = parser.parse_args(argv)
    try:
        if args.command == "status":
            return show_status()
        service = QoSService(QoSConfig.from_env(load_runtime_environment()))
        if args.command == "restore":
            if os.geteuid() != 0:
                raise RuntimeError("Run restore with sudo.")
            service.restore()
            return 0
        if os.geteuid() != 0:
            raise RuntimeError("The daemon must run as root (CAP_NET_ADMIN is required).")
        signal.signal(signal.SIGTERM, service.stop)
        signal.signal(signal.SIGINT, service.stop)
        service.run_forever()
        return 0
    except (RuntimeError, ValueError, OSError, subprocess.TimeoutExpired) as exc:
        print(f"[FLASH][QOS][ERROR] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
