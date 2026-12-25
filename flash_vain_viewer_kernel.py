#!/usr/bin/env python3
"""Read-only inventory of documented Linux kernel hardware interfaces.

Only selected sysfs/procfs attributes are read. No hardware node is opened, no
sysfs control is written, and no raw bus/MMIO/port transaction is performed.
"""
from __future__ import annotations

import gzip
import re
from pathlib import Path
from typing import Any, Iterable, Mapping


def read_value(path: str | Path, limit: int = 2048) -> str:
    """Read one bounded text attribute; missing/restricted data stays absent."""
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")[:limit].strip()
    except (OSError, PermissionError, UnicodeError):
        return ""


def parse_cpu_list(value: str, limit: int = 512) -> list[int]:
    """Parse Linux cpulist syntax such as '0-3,8,10-11' with a hard bound."""
    cpus: set[int] = set()
    for token in value.split(","):
        token = token.strip()
        if not token:
            continue
        try:
            if "-" in token:
                first, last = (int(part) for part in token.split("-", 1))
                if first < 0 or last < first:
                    continue
                last = min(last, first + max(0, limit - len(cpus)) - 1)
                if last >= first:
                    cpus.update(range(first, last + 1))
            else:
                number = int(token)
                if number >= 0:
                    cpus.add(number)
        except ValueError:
            continue
        if len(cpus) >= limit:
            break
    return sorted(cpus)[:limit]


def _children(root: Path, pattern: str, limit: int = 256) -> list[Path]:
    try:
        return sorted(root.glob(pattern), key=lambda item: item.name)[:limit]
    except OSError:
        return []


def collect_cpu_topology(root: str | Path = "/sys/devices/system/cpu") -> list[dict[str, Any]]:
    """Collect per-logical-CPU topology and cpuidle state counters."""
    root = Path(root)
    online_cpus = set(parse_cpu_list(read_value(root / "online")))
    rows: list[dict[str, Any]] = []
    for cpu_path in _children(root, "cpu[0-9]*", 512):
        if not cpu_path.name[3:].isdigit():
            continue
        cpu_id = int(cpu_path.name[3:])
        topology = cpu_path / "topology"
        online_attr = read_value(cpu_path / "online")
        fields: dict[str, str] = {}
        for name in (
            "physical_package_id", "die_id", "cluster_id", "core_id",
            "thread_siblings_list", "core_siblings_list",
            "package_cpus_list", "llc_shared_cpu_list",
        ):
            value = read_value(topology / name, 512)
            if value:
                fields[name] = value
        idle_states: list[dict[str, str]] = []
        for state_path in _children(cpu_path / "cpuidle", "state*", 32):
            if not state_path.name[5:].isdigit():
                continue
            state = {"state": state_path.name}
            for name in ("name", "desc", "latency", "residency", "usage", "time"):
                value = read_value(state_path / name, 512)
                if value:
                    state[name] = value
            if len(state) > 1:
                idle_states.append(state)
        rows.append({
            "cpu": cpu_id,
            "online": (cpu_id in online_cpus) if online_cpus else online_attr != "0",
            "topology": fields,
            "cpuidle": idle_states,
        })
    return rows


def collect_thermal(root: str | Path = "/sys/class/thermal") -> dict[str, list[dict[str, Any]]]:
    """Read thermal-zone and cooling-device telemetry, never control attributes."""
    root = Path(root)
    zones: list[dict[str, Any]] = []
    for zone_path in _children(root, "thermal_zone[0-9]*", 128):
        if not zone_path.name.removeprefix("thermal_zone").isdigit():
            continue
        row: dict[str, Any] = {"zone": zone_path.name}
        for name in ("type", "mode", "policy"):
            value = read_value(zone_path / name, 512)
            if value:
                row[name] = value
        temp = read_value(zone_path / "temp", 128)
        if temp:
            row["temp_millidegrees_c"] = temp
            try:
                row["temperature_c"] = round(int(temp) / 1000.0, 3)
            except ValueError:
                pass
        trips: list[dict[str, str]] = []
        for temp_path in _children(zone_path, "trip_point_*_temp", 64):
            match = re.fullmatch(r"trip_point_(\d+)_temp", temp_path.name)
            if not match:
                continue
            index = match.group(1)
            trip = {"index": index, "temp_millidegrees_c": read_value(temp_path, 128)}
            for suffix in ("type", "hyst"):
                value = read_value(zone_path / f"trip_point_{index}_{suffix}", 128)
                if value:
                    trip[suffix] = value
            trips.append(trip)
        row["trip_points"] = trips
        zones.append(row)
    cooling: list[dict[str, str]] = []
    for path in _children(root, "cooling_device[0-9]*", 128):
        if not path.name.removeprefix("cooling_device").isdigit():
            continue
        row = {"device": path.name}
        for name in ("type", "cur_state", "max_state"):
            value = read_value(path / name, 512)
            if value:
                row[name] = value
        if len(row) > 1:
            cooling.append(row)
    return {"zones": zones, "cooling_devices": cooling}


def _walk_bounded(root: Path, max_depth: int = 6, max_nodes: int = 256) -> Iterable[Path]:
    """Walk a bounded sysfs subtree, resolving class symlinks and avoiding loops."""
    stack: list[tuple[Path, int]] = [(root, 0)]
    visited: set[str] = set()
    count = 0
    while stack and count < max_nodes:
        path, depth = stack.pop()
        try:
            resolved = str(path.resolve(strict=True))
            if resolved in visited or not path.is_dir():
                continue
            visited.add(resolved)
        except OSError:
            continue
        count += 1
        yield path
        if depth >= max_depth:
            continue
        try:
            children = sorted(path.iterdir(), key=lambda item: item.name, reverse=True)
        except OSError:
            continue
        for child in children:
            try:
                if child.is_dir():
                    stack.append((child, depth + 1))
            except OSError:
                continue


def collect_powercap(root: str | Path = "/sys/class/powercap") -> list[dict[str, Any]]:
    """Read RAPL/powercap energy counters and report, but never change, constraints."""
    root = Path(root)
    zones: list[dict[str, Any]] = []
    for path in _walk_bounded(root):
        name = read_value(path / "name", 256)
        energy = read_value(path / "energy_uj", 128)
        power = read_value(path / "power_uw", 128)
        if not (name or energy or power):
            continue
        row: dict[str, Any] = {
            "zone": path.name,
            "path": str(path.relative_to(root)) if path != root else ".",
        }
        if name:
            row["name"] = name
        if energy:
            row["energy_uj"] = energy
        for key in ("max_energy_range_uj", "power_uw", "enabled"):
            value = read_value(path / key, 128)
            if value:
                row[key] = value
        constraints = []
        for constraint_path in _children(path, "constraint_*_name", 32):
            match = re.fullmatch(r"constraint_(\d+)_name", constraint_path.name)
            if not match:
                continue
            index = match.group(1)
            item = {"name": read_value(constraint_path, 256)}
            for suffix in ("power_limit_uw", "time_window_us", "max_power_uw"):
                value = read_value(path / f"constraint_{index}_{suffix}", 128)
                if value:
                    item[suffix] = value
            constraints.append(item)
        if constraints:
            row["constraints"] = constraints
        zones.append(row)
    return zones[:128]


def collect_storage(root: str | Path = "/sys/block") -> list[dict[str, Any]]:
    """Read block-device identity and queue geometry without opening block nodes."""
    root = Path(root)
    fields = (
        "logical_block_size", "physical_block_size", "minimum_io_size",
        "optimal_io_size", "rotational", "scheduler", "nr_requests",
        "read_ahead_kb", "max_sectors_kb", "discard_granularity",
        "discard_max_bytes", "write_cache",
    )
    devices: list[dict[str, Any]] = []
    for path in _children(root, "*", 128):
        if path.name.startswith("."):
            continue
        row: dict[str, Any] = {"device": path.name}
        sectors = read_value(path / "size", 128)
        if sectors:
            row["sectors_512"] = sectors
            try:
                row["capacity_bytes"] = int(sectors) * 512
            except ValueError:
                pass
        for name in ("ro", "removable"):
            value = read_value(path / name, 128)
            if value:
                row[name] = value
        for name in ("model", "vendor"):
            value = read_value(path / "device" / name, 256)
            if value:
                row[name] = value
        try:
            driver = path / "device" / "driver"
            if driver.exists():
                row["driver"] = driver.resolve().name
        except OSError:
            pass
        queue = {
            name: value for name in fields
            if (value := read_value(path / "queue" / name, 512))
        }
        if queue:
            row["queue"] = queue
        devices.append(row)
    return devices


def collect_nvme_controllers(root: str | Path = "/sys/class/nvme") -> list[dict[str, str]]:
    """Read stable, non-serial NVMe controller attributes only."""
    root = Path(root)
    controllers = []
    for path in _children(root, "nvme[0-9]*", 64):
        if not re.fullmatch(r"nvme\d+", path.name):
            continue
        row = {"controller": path.name}
        for attribute in ("model", "firmware_rev", "cntlid", "cntrltype", "dctype", "transport"):
            value = read_value(path / attribute, 512)
            if value:
                row[attribute] = value
        if len(row) > 1:
            controllers.append(row)
    return controllers


def collect_power_supplies(root: str | Path = "/sys/class/power_supply") -> list[dict[str, Any]]:
    """Read battery/UPS/AC/USB supply measurements; serial numbers are never read."""
    root = Path(root)
    properties = (
        "type", "status", "online", "present", "capacity", "health",
        "voltage_now", "voltage_min_design", "current_now", "current_avg",
        "power_now", "energy_now", "energy_full", "energy_full_design",
        "charge_now", "charge_full", "charge_full_design", "temp",
        "time_to_empty_now", "time_to_full_now",
    )
    units = {
        "voltage_now": "µV", "voltage_min_design": "µV",
        "current_now": "µA", "current_avg": "µA", "power_now": "µW",
        "energy_now": "µWh", "energy_full": "µWh",
        "energy_full_design": "µWh", "charge_now": "µAh",
        "charge_full": "µAh", "charge_full_design": "µAh",
        "temp": "0.1 °C", "time_to_empty_now": "seconds",
        "time_to_full_now": "seconds", "capacity": "%",
    }
    supplies = []
    for path in _children(root, "*", 64):
        if not path.is_dir():
            continue
        row: dict[str, Any] = {"supply": path.name, "properties": {}}
        for name in properties:
            value = read_value(path / name, 256)
            if value:
                row["properties"][name] = {"value": value, "unit": units.get(name, "")}
        if row["properties"]:
            supplies.append(row)
    return supplies


def collect_iio_devices(root: str | Path = "/sys/bus/iio/devices") -> list[dict[str, Any]]:
    """Read IIO device names and a narrow allow-list of scalar channel attributes."""
    root = Path(root)
    channel = re.compile(
        r"^(?:in|out)_(?:temp|voltage|current|pressure|humidity|illuminance|"
        r"intensity|accel|anglvel|magn|rotation|resistance|capacitance)(?:_[xyz])?\d*_(?:input|raw|scale|offset|calibscale|calibbias)$"
    )
    common = {"sampling_frequency", "sampling_frequency_available"}
    devices = []
    for path in _children(root, "iio:device*", 64):
        if not path.name.startswith("iio:device"):
            continue
        row: dict[str, Any] = {"device": path.name}
        name = read_value(path / "name", 256)
        if name:
            row["name"] = name
        attributes = {}
        try:
            entries = sorted(path.iterdir(), key=lambda item: item.name)
        except OSError:
            entries = []
        for entry in entries:
            if not entry.is_file() or not (entry.name in common or channel.fullmatch(entry.name)):
                continue
            value = read_value(entry, 512)
            if value:
                attributes[entry.name] = value
            if len(attributes) >= 128:
                break
        row["attributes"] = attributes
        devices.append(row)
    return devices


def collect_pmu_inventory(root: str | Path = "/sys/bus/event_source/devices") -> list[dict[str, Any]]:
    """List kernel-registered PMUs and advertised events; do not program counters."""
    root = Path(root)
    result = []
    for path in _children(root, "*", 128):
        if not path.is_dir():
            continue
        row: dict[str, Any] = {"pmu": path.name}
        for name in ("type", "cpus", "cpumask"):
            value = read_value(path / name, 512)
            if value:
                row[name] = value
        for directory in ("events", "format"):
            values = {}
            for entry in _children(path / directory, "*", 96):
                if entry.is_file():
                    value = read_value(entry, 512)
                    if value:
                        values[entry.name] = value
            if values:
                row[directory] = values
        result.append(row)
    return result


DEFAULT_BUS_PATHS = {
    "PCI": "/sys/bus/pci/devices", "USB": "/sys/bus/usb/devices",
    "I2C": "/sys/bus/i2c/devices", "SPI": "/sys/bus/spi/devices",
    "Platform": "/sys/bus/platform/devices", "VirtIO": "/sys/bus/virtio/devices",
    "NVMe": "/sys/bus/nvme/devices", "SCSI": "/sys/bus/scsi/devices",
    "ATA": "/sys/bus/ata/devices", "Thunderbolt": "/sys/bus/thunderbolt/devices",
}


def collect_bus_inventory(paths: Mapping[str, str | Path] | None = None) -> list[dict[str, Any]]:
    result = []
    for bus_name, bus_root in (paths or DEFAULT_BUS_PATHS).items():
        root = Path(bus_root)
        try:
            entries = sorted(root.iterdir(), key=lambda item: item.name)
        except OSError:
            entries = []
        devices = []
        for entry in entries[:512]:
            if entry.name.startswith("."):
                continue
            item = {"name": entry.name}
            try:
                driver = entry / "driver"
                if driver.exists():
                    item["driver"] = driver.resolve().name
            except OSError:
                pass
            for attr, output in (
                ("vendor", "vendor"), ("device", "device_id"), ("class", "class"),
                ("idVendor", "vendor"), ("idProduct", "product_id"),
                ("product", "product"), ("name", "description"),
            ):
                value = read_value(entry / attr, 256)
                if value:
                    item.setdefault(output, value)
            devices.append(item)
            if len(devices) >= 64:
                break
        if entries:
            result.append({"bus": bus_name, "device_count": len(entries), "devices": devices})
    return result


def collect_iommu_groups(root: str | Path = "/sys/kernel/iommu_groups") -> list[dict[str, Any]]:
    """Enumerate IOMMU group membership; never map or program DMA memory."""
    root = Path(root)
    groups = []
    for group_path in _children(root, "*", 256):
        if not group_path.name.isdigit():
            continue
        devices = []
        try:
            entries = sorted((group_path / "devices").iterdir(), key=lambda item: item.name)
        except OSError:
            entries = []
        for entry in entries[:64]:
            device_path = entry
            try:
                device_path = entry.resolve(strict=True)
            except OSError:
                pass
            item = {"device": entry.name}
            try:
                driver = device_path / "driver"
                if driver.exists():
                    item["driver"] = driver.resolve().name
            except OSError:
                pass
            for attr, key in (("vendor", "vendor"), ("device", "device_id"), ("class", "class")):
                value = read_value(device_path / attr, 128)
                if value:
                    item[key] = value
            devices.append(item)
        groups.append({"group": group_path.name, "devices": devices})
    return groups


def collect_numa(root: str | Path = "/sys/devices/system/node") -> list[dict[str, Any]]:
    """Report NUMA node membership, memory summary and distance matrix."""
    root = Path(root)
    nodes = []
    for path in _children(root, "node[0-9]*", 128):
        if not re.fullmatch(r"node\d+", path.name):
            continue
        row = {"node": path.name}
        for name in ("cpulist", "distance", "meminfo"):
            value = read_value(path / name, 8000)
            if value:
                row[name] = value
        hugepages = []
        for huge in _children(path, "hugepages/hugepages-*", 64):
            item = {"page_size": huge.name.removeprefix("hugepages-")}
            for name in ("nr_hugepages", "free_hugepages", "surplus_hugepages"):
                value = read_value(huge / name, 128)
                if value:
                    item[name] = value
            hugepages.append(item)
        if hugepages:
            row["hugepages"] = hugepages
        nodes.append(row)
    return nodes


def parse_proc_counter_table(text: str, row_limit: int = 512) -> list[dict[str, Any]]:
    """Parse /proc/interrupts or /proc/softirqs into labeled per-CPU counters."""
    lines = text.splitlines()
    if not lines:
        return []
    header = lines[0].split()
    cpu_columns = [token for token in header if re.fullmatch(r"CPU\d+", token)]
    if not cpu_columns:
        return []
    result = []
    for line in lines[1:row_limit + 1]:
        if ":" not in line:
            continue
        label, rest = line.split(":", 1)
        tokens = rest.split()
        counts = []
        for token in tokens[:len(cpu_columns)]:
            if not token.isdigit():
                counts = []
                break
            counts.append(int(token))
        if not counts:
            continue
        description = " ".join(tokens[len(cpu_columns):])[:512]
        result.append({
            "label": label.strip(),
            "counts": dict(zip(cpu_columns, counts)),
            "description": description,
            "total": sum(counts),
        })
    return result


def collect_interrupts(interrupts_path: str | Path = "/proc/interrupts",
                       softirqs_path: str | Path = "/proc/softirqs") -> dict[str, Any]:
    return {
        "interrupts": parse_proc_counter_table(read_value(interrupts_path, 200_000)),
        "softirqs": parse_proc_counter_table(read_value(softirqs_path, 80_000)),
    }


def collect_pressure(root: str | Path = "/proc/pressure") -> dict[str, str]:
    root = Path(root)
    result = {}
    for name in ("cpu", "memory", "io"):
        value = read_value(root / name, 4000)
        if value:
            result[name] = value
    return result


def collect_kernel_environment(release: str | None = None) -> dict[str, Any]:
    """Expose restrictions/capabilities relevant to interpreting hardware probes."""
    root = Path("/sys/kernel/security")
    lockdown = read_value(root / "lockdown", 512)
    try:
        from platform import release as platform_release
        kernel_release = release or platform_release()
    except Exception:
        kernel_release = release or "unknown"
    config_path = Path("/boot") / f"config-{kernel_release}"
    config = read_value(config_path, 2_000_000)
    if not config:
        proc_config = Path("/proc/config.gz")
        try:
            with gzip.open(proc_config, "rt", encoding="utf-8", errors="replace") as handle:
                config = handle.read(2_000_000)
        except (OSError, EOFError):
            config = ""
    interesting = (
        "CONFIG_SYSFS", "CONFIG_HWMON", "CONFIG_THERMAL",
        "CONFIG_CPU_IDLE", "CONFIG_CPU_FREQ", "CONFIG_IIO",
        "CONFIG_EDAC", "CONFIG_ACPI", "CONFIG_PCI",
        "CONFIG_IOMMU_SUPPORT", "CONFIG_PERF_EVENTS",
        "CONFIG_NVMEM", "CONFIG_PM", "CONFIG_POWER_SUPPLY",
    )
    options = {}
    if config:
        for line in config.splitlines():
            if line.startswith(interesting) and "=" in line:
                key, value = line.split("=", 1)
                options[key] = value
            elif line.startswith("# ") and line.endswith(" is not set"):
                key = line[2:-len(" is not set")]
                if key in interesting:
                    options[key] = "not set"
    return {
        "lockdown": lockdown or "Not exposed",
        "kernel_tainted": read_value("/proc/sys/kernel/tainted", 128) or "Not exposed",
        "perf_event_paranoid": read_value("/proc/sys/kernel/perf_event_paranoid", 128) or "Not exposed",
        "config_file": str(config_path) if config else "Not exposed",
        "config_options": options,
    }


def collect_drm_connectors(root: str | Path = "/sys/class/drm") -> list[dict[str, Any]]:
    """Read display connector status and mode list without reading EDID identity data."""
    root = Path(root)
    connectors = []
    for path in _children(root, "card*-*", 128):
        if not re.fullmatch(r"card\d+-.+", path.name):
            continue
        status = read_value(path / "status", 128)
        if not status:
            continue
        row: dict[str, Any] = {"connector": path.name, "status": status}
        for name in ("enabled", "dpms", "modes"):
            value = read_value(path / name, 4000)
            if value:
                row[name] = value.splitlines()[:32] if name == "modes" else value
        connectors.append(row)
    return connectors



def collect_usb_inventory(root: str | Path = "/sys/bus/usb/devices",
                          limit: int = 256) -> list[dict[str, Any]]:
    """Read USB descriptors and interface drivers; intentionally omit serial fields."""
    root = Path(root)
    rows: list[dict[str, Any]] = []
    device_re = re.compile(r"^\d+-\d+(?:\.\d+)*$")
    fields = (
        "busnum", "devnum", "devpath", "speed", "version", "bcdUSB",
        "bDeviceClass", "bDeviceSubClass", "bDeviceProtocol", "bMaxPacketSize0",
        "bNumConfigurations", "bNumInterfaces", "idVendor", "idProduct",
        "manufacturer", "product", "authorized",
    )
    try:
        devices = sorted(root.iterdir(), key=lambda item: item.name)
    except OSError:
        return rows
    for path in devices[:max(0, min(limit, 512))]:
        if not device_re.fullmatch(path.name):
            continue
        row: dict[str, Any] = {"device": path.name, "attributes": {}}
        for name in fields:
            value = read_value(path / name, 512)
            if value:
                row["attributes"][name] = value
        try:
            driver = path / "driver"
            if driver.exists():
                row["driver"] = driver.resolve(strict=True).name
        except OSError:
            row["driver"] = "unavailable"
        interfaces: list[dict[str, str]] = []
        for interface in devices:
            if not interface.name.startswith(path.name + ":"):
                continue
            item: dict[str, str] = {"interface": interface.name}
            for name in (
                "bInterfaceNumber", "bAlternateSetting", "bNumEndpoints",
                "bInterfaceClass", "bInterfaceSubClass", "bInterfaceProtocol",
                "interface",
            ):
                value = read_value(interface / name, 512)
                if value:
                    item[name] = value
            try:
                driver = interface / "driver"
                if driver.exists():
                    item["driver"] = driver.resolve(strict=True).name
            except OSError:
                item["driver"] = "unavailable"
            if len(item) > 1:
                interfaces.append(item)
        if interfaces:
            row["interfaces"] = interfaces
        rows.append(row)
    return rows


def collect_hid_input_inventory(
    hid_root: str | Path = "/sys/bus/hid/devices",
    input_root: str | Path = "/sys/class/input",
    limit: int = 256,
) -> dict[str, list[dict[str, Any]]]:
    """Inventory HID and Linux input identities without phys/uniq address leakage."""
    hid_devices: list[dict[str, Any]] = []
    input_devices: list[dict[str, Any]] = []
    allowed_uevent = {"HID_ID", "HID_NAME", "HID_MODALIAS"}
    for path in _children(Path(hid_root), "*", max(0, min(limit, 512))):
        row: dict[str, Any] = {"device": path.name}
        uevent = read_value(path / "uevent", 4096)
        for line in uevent.splitlines():
            if "=" not in line:
                continue
            key, value = line.split("=", 1)
            if key in allowed_uevent and value:
                row[key.lower()] = value[:512]
        try:
            driver = path / "driver"
            if driver.exists():
                row["driver"] = driver.resolve(strict=True).name
        except OSError:
            row["driver"] = "unavailable"
        if len(row) > 1:
            hid_devices.append(row)

    for path in _children(Path(input_root), "input[0-9]*", max(0, min(limit, 512))):
        if not re.fullmatch(r"input\d+", path.name):
            continue
        row: dict[str, Any] = {"device": path.name}
        name = read_value(path / "name", 512)
        if name:
            row["name"] = name
        identity = {}
        for attribute in ("bustype", "vendor", "product", "version"):
            value = read_value(path / "id" / attribute, 128)
            if value:
                identity[attribute] = value
        if identity:
            row["id"] = identity
        capabilities = {}
        for attribute in ("ev", "key", "rel", "abs", "msc", "led", "snd", "ff", "sw"):
            value = read_value(path / "capabilities" / attribute, 4096)
            if value:
                capabilities[attribute] = value
        if capabilities:
            row["capabilities"] = capabilities
        try:
            driver = path / "device" / "driver"
            if driver.exists():
                row["driver"] = driver.resolve(strict=True).name
        except OSError:
            row["driver"] = "unavailable"
        if len(row) > 1:
            input_devices.append(row)
    return {"hid_devices": hid_devices, "input_devices": input_devices}


def collect_kernel_hardware(roots: Mapping[str, str | Path] | None = None) -> dict[str, Any]:
    """Collect documented read-only hardware telemetry families in one snapshot."""
    roots = roots or {}
    buses = roots.get("buses")
    return {
        "cpu_topology": collect_cpu_topology(roots.get("cpu", "/sys/devices/system/cpu")),
        "thermal": collect_thermal(roots.get("thermal", "/sys/class/thermal")),
        "powercap": collect_powercap(roots.get("powercap", "/sys/class/powercap")),
        "storage": collect_storage(roots.get("block", "/sys/block")),
        "nvme": collect_nvme_controllers(roots.get("nvme", "/sys/class/nvme")),
        "power_supplies": collect_power_supplies(roots.get("power_supply", "/sys/class/power_supply")),
        "iio": collect_iio_devices(roots.get("iio", "/sys/bus/iio/devices")),
        "pmus": collect_pmu_inventory(roots.get("pmu", "/sys/bus/event_source/devices")),
        "buses": collect_bus_inventory(buses if isinstance(buses, Mapping) else None),
        "usb_devices": collect_usb_inventory(roots.get("usb", "/sys/bus/usb/devices")),
        "hid_input": collect_hid_input_inventory(
            roots.get("hid", "/sys/bus/hid/devices"), roots.get("input", "/sys/class/input"),
        ),
        "iommu_groups": collect_iommu_groups(roots.get("iommu", "/sys/kernel/iommu_groups")),
        "numa": collect_numa(roots.get("numa", "/sys/devices/system/node")),
        "interrupts": collect_interrupts(
            roots.get("interrupts", "/proc/interrupts"),
            roots.get("softirqs", "/proc/softirqs"),
        ),
        "pressure": collect_pressure(roots.get("pressure", "/proc/pressure")),
        "kernel_environment": collect_kernel_environment(roots.get("kernel_release")),
        "display_connectors": collect_drm_connectors(roots.get("drm", "/sys/class/drm")),
        "read_only": True,
    }
