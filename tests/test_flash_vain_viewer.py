#!/usr/bin/env python3
"""Regression tests for the FLASH VAIN Viewer parsing core."""

import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import flash_vain_viewer as viewer
import flash_vain_viewer_root as root_helper
import flash_vain_viewer_kernel as kernel

MODULE = ROOT / "flash_vain_viewer_core.py"
SPEC = importlib.util.spec_from_file_location("flash_vain_viewer_core", MODULE)
core = importlib.util.module_from_spec(SPEC) if SPEC else None
if SPEC and SPEC.loader:
    SPEC.loader.exec_module(core)


class FlashVainViewerCoreTests(unittest.TestCase):
    def test_module_exists_and_compiles(self):
        self.assertTrue(MODULE.is_file())
        self.assertIsNotNone(core)

    def test_cpuinfo_parser_detects_intel_without_assuming_model_generation(self):
        parsed = core.parse_cpuinfo(
            "processor : 0\nvendor_id : GenuineIntel\ncpu family : 6\n"
            "model : 183\nmodel name : Intel(R) Example CPU\nstepping : 1\nmicrocode : 0x123\n"
        )
        self.assertEqual(parsed["vendor"], "Intel")
        self.assertEqual(parsed["family"], "6")
        self.assertEqual(parsed["model"], "183")
        self.assertEqual(parsed["microcode"], "0x123")

    def test_cpuinfo_parser_detects_amd_and_keeps_unknown_fields_explicit(self):
        parsed = core.parse_cpuinfo(
            "processor : 0\nvendor_id : AuthenticAMD\ncpu family : 26\n"
            "model : 68\nmodel name : AMD Example CPU\n"
        )
        self.assertEqual(parsed["vendor"], "AMD")
        self.assertEqual(parsed["stepping"], "Not exposed")

    def test_dmi_parser_extracts_multiple_ddr_generations_and_redacts_identifiers(self):
        source = """
Handle 0x0010, DMI type 17, 92 bytes.
Memory Device
Array Handle: 0x0001
Error Information Handle: Not Provided
Total Width: 64 bits
Data Width: 64 bits
Size: 16 GB
Form Factor: DIMM
Locator: DIMM_A1
Bank Locator: P0 CHANNEL A
Type: DDR5
Speed: 5600 MT/s
Configured Memory Speed: 5200 MT/s
Manufacturer: Example Memory
Serial Number: A1B2C3D4
Part Number: EXAMPLE-5600
Rank: 2

Handle 0x0011, DMI type 17, 92 bytes.
Memory Device
Size: 8 GB
Form Factor: DIMM
Locator: DIMM_B1
Type: DDR5
Speed: 4800 MT/s
Configured Memory Speed: 4800 MT/s
Manufacturer: Example Memory
Serial Number: Z9Y8X7W6
Part Number: EXAMPLE-4800
Rank: 1

Handle 0x0012, DMI type 17, 92 bytes.
Memory Device
Size: No Module Installed
Locator: DIMM_C1
Type: Unknown
"""
        records = core.parse_dmi_sections(source)
        dimms = core.extract_dimm_records(source)
        self.assertEqual(len(records), 3)
        self.assertEqual(len(dimms), 2)
        self.assertEqual(dimms[0]["type"], "DDR5")
        self.assertEqual(dimms[0]["configured_speed"], "5200 MT/s")
        self.assertEqual(dimms[1]["locator"], "DIMM_B1")
        self.assertNotIn("A1B2C3D4", core.redact_sensitive_dmi(source))
        self.assertEqual(core.infer_memory_generation(dimms), "DDR5")

    def test_memory_generation_can_be_inferred_from_spd_when_smbios_is_blank(self):
        self.assertEqual(core.infer_memory_generation([], "Fundamental Memory type: DDR4 SDRAM"), "DDR4")
        self.assertEqual(core.infer_memory_generation([], ""), "Not exposed")

    def test_cpuinfo_and_kernel_cmdline_redactors_hide_unique_identifiers(self):
        cpuinfo = "processor : 0\nSerial : 0123456789abcdef\nmodel name : Example CPU\n"
        self.assertNotIn("0123456789abcdef", core.redact_cpuinfo(cpuinfo))
        self.assertIn("model name : Example CPU", core.redact_cpuinfo(cpuinfo))
        cmdline = "BOOT_IMAGE=/vmlinuz root=UUID=deadbeef-1234 ro cryptdevice=UUID=abc:crypt"
        redacted = core.redact_kernel_cmdline(cmdline)
        self.assertNotIn("deadbeef", redacted)
        self.assertNotIn("abc:crypt", redacted)
        self.assertIn("root=[redacted]", redacted)

    def test_meminfo_parser_preserves_units(self):
        parsed = core.parse_meminfo("MemTotal:       16384000 kB\nMemAvailable:    8000000 kB\n")
        self.assertEqual(parsed["MemTotal"], "16384000 kB")
        self.assertEqual(parsed["MemAvailable"], "8000000 kB")

    def test_byte_formatter_handles_missing_large_and_invalid_values(self):
        self.assertEqual(core.format_bytes(None), "Not exposed")
        self.assertEqual(core.format_bytes(1024 ** 3), "1.00 GiB")
        with self.assertRaises(ValueError):
            core.format_bytes(-1)


class FlashVainViewerInstallPolicyTests(unittest.TestCase):
    INSTALLER = ROOT / "install-flash-vain-viewer.sh"
    HELPER = ROOT / "flash_vain_viewer_root.py"
    VIEWER = ROOT / "flash_vain_viewer.py"

    def test_installer_autoloads_only_the_standard_msr_module_on_x86(self):
        source = self.INSTALLER.read_text(encoding="utf-8")
        self.assertIn("/etc/modules-load.d/flash-vain-viewer.conf", source)
        self.assertIn("BOOT_MODULES+=(msr)", source)
        self.assertIn("for module in ee1004 spd5118 at24 eeprom; do", source)
        self.assertIn('modprobe -n -q "$module"', source)
        self.assertRegex(source, r"uname -m")
        self.assertIn('if [[ "$ARCH" == "x86_64" || "$ARCH" =~ ^i[3-6]86$ ]]; then', source)

    def test_installer_includes_read_only_network_inspection_dependency(self):
        source = self.INSTALLER.read_text(encoding="utf-8")
        self.assertIn("ethtool", source)
        viewer = self.VIEWER.read_text(encoding="utf-8")
        self.assertIn('collect_network_info', viewer)
        self.assertIn('collect_gpu_info', viewer)
        self.assertNotIn('"-K"', viewer)
        self.assertNotIn('"-G"', viewer)

    def test_installer_does_not_enable_legacy_or_arbitrary_io_driver_names(self):
        source = self.INSTALLER.read_text(encoding="utf-8")
        self.assertNotIn("policykit-1", source)
        for driver_name in ("winring0", "pawnio", "inpoutx", "winio"):
            self.assertNotIn(driver_name, source.lower())

    def test_privileged_helper_stays_allowlisted_and_read_only(self):
        source = self.HELPER.read_text(encoding="utf-8")
        for action in ('args == ["inventory"]', 'args == ["spd"]',
                       'args == ["enable-msr"]', 'args == ["safe-controls"]',
                       'args[0] == "set-cpufreq-policy"',
                       'args[0] == "set-pci-runtime-power"'):
            self.assertIn(action, source)
        self.assertIn("Allowed actions:", source)
        self.assertIn("read_allowlisted_msrs", source)
        self.assertNotIn("wrmsr", source.lower())
        self.assertNotIn("/dev/mem", source)
        self.assertNotIn("ioperm", source.lower())

    def test_viewer_documents_boot_autoload_without_claiming_full_root_gui(self):
        source = self.VIEWER.read_text(encoding="utf-8")
        self.assertIn("configured to load at boot", source)
        self.assertIn("INVENTORY: READ-ONLY", source)
        self.assertIn("SAFE CONTROLS: KERNEL-VALIDATED", source)
        self.assertIn("PRIVILEGE: POLICYKIT", source)


if __name__ == "__main__":
    unittest.main()


class FlashVainViewerHardwareTreeTests(unittest.TestCase):
    def test_lshw_formatter_shows_hardware_tree_without_unique_serials(self):
        tree = {
            "class": "system",
            "description": "Computer",
            "product": "Example Workstation",
            "serial": "SYSTEM-SERIAL-SECRET",
            "children": [
                {
                    "class": "storage",
                    "description": "NVMe controller",
                    "vendor": "Example Vendor",
                    "product": "Example NVMe Controller",
                    "businfo": "pci@0000:01:00.0",
                    "serial": "DEVICE-SERIAL-SECRET",
                    "configuration": {"driver": "nvme", "speed": "8GT/s"},
                    "children": [
                        {
                            "class": "disk",
                            "description": "NVMe SSD",
                            "product": "Example 2TB SSD",
                            "size": 2000000000000,
                        }
                    ],
                }
            ],
        }
        report = "\n".join(viewer.format_lshw_summary(tree))
        self.assertIn("Example Workstation", report)
        self.assertIn("Example NVMe Controller", report)
        self.assertIn("driver: nvme", report)
        self.assertIn("NVMe SSD", report)
        self.assertNotIn("SYSTEM-SERIAL-SECRET", report)
        self.assertNotIn("DEVICE-SERIAL-SECRET", report)

    def test_privileged_inventory_requests_sanitized_lshw_json(self):
        source = (ROOT / "flash_vain_viewer_root.py").read_text(encoding="utf-8")
        self.assertIn('["lshw", "-json", "-sanitize", "-notime", "-quiet"]', source)
        self.assertIn('"lshw_tree"', source)
        viewer_source = (ROOT / "flash_vain_viewer.py").read_text(encoding="utf-8")
        self.assertIn("format_lshw_summary", viewer_source)



class FlashVainViewerAutomaticHardwareProbeTests(unittest.TestCase):
    def test_installer_configures_known_spd_drivers_only_when_available(self):
        source = (ROOT / "install-flash-vain-viewer.sh").read_text(encoding="utf-8")
        self.assertIn("ee1004", source)
        self.assertIn("spd5118", source)
        self.assertIn("modules-load.d/flash-vain-viewer.conf", source)
        self.assertIn("modprobe -n -q", source)
        module_config = source.split("BOOT_MODULES=()", 1)[1].split("MODULES_LOAD_FILE", 1)[0]
        self.assertNotIn("i2c-dev", module_config)
        self.assertNotIn("i2cdetect", source)

    def test_root_inventory_runs_spd_scan_and_returns_devices_with_msr(self):
        source = (ROOT / "flash_vain_viewer_root.py").read_text(encoding="utf-8")
        inventory = source[source.index("def inventory()"):source.index("def spd()")]
        self.assertIn('spd_data = spd()', inventory)
        self.assertIn('"spd": spd_data', inventory)
        self.assertIn('"msr": read_allowlisted_msrs()', inventory)

    def test_spd_collector_reads_only_kernel_exposed_eeprom_attributes(self):
        source = (ROOT / "flash_vain_viewer_root.py").read_text(encoding="utf-8")
        self.assertIn("/sys/bus/i2c/devices", source)
        self.assertIn("/sys/bus/nvmem/devices", source)
        self.assertIn('path.open("rb")', source)
        self.assertIn("handle.read(4096)", source)
        self.assertIn("decode-dimms", source)
        self.assertNotIn("i2cset", source.lower())
        self.assertNotIn("i2cdump", source.lower())

    def test_viewer_schedules_one_automatic_privileged_probe_after_initial_scan(self):
        source = (ROOT / "flash_vain_viewer.py").read_text(encoding="utf-8")
        self.assertIn("_auto_privileged_scan_pending", source)
        self.assertIn("deep_probe(automatic=True)", source)
        self.assertIn("_automatic_privileged_probe_attempted", source)
        self.assertIn("def deep_probe(self, automatic: bool = False)", source)
        self.assertIn('memory["spd_text"]', source)
        self.assertIn('"spd_devices"', source)


class FlashVainViewerPerCpuMsrTests(unittest.TestCase):
    def test_all_cpu_msr_reader_maps_rdmsr_values_to_online_cpu_ids(self):
        with patch.object(root_helper, "online_cpu_ids", return_value=[0, 2, 4]):
            with patch.object(root_helper, "run", return_value=(0, "aa\nbb\ncc\n", "")):
                result = root_helper.read_allowlisted_msr_all_cpus("/usr/bin/rdmsr", "0xE8")
        self.assertEqual(result, {"0": "aa", "2": "bb", "4": "cc"})

    def test_all_cpu_msr_reader_marks_mismatched_cpu_output_unavailable(self):
        with patch.object(root_helper, "online_cpu_ids", return_value=[0, 1, 2]):
            with patch.object(root_helper, "run", return_value=(0, "aa\nbb\n", "")):
                result = root_helper.read_allowlisted_msr_all_cpus("/usr/bin/rdmsr", "0xE8")
        self.assertTrue(all(value.startswith("Unavailable:") for value in result.values()))


class FlashKernelHardwareTests(unittest.TestCase):
    def write_fixture(self, root, relative, value):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(str(value), encoding="utf-8")
        return path

    def test_cpu_list_parser_handles_ranges_and_bounds(self):
        self.assertEqual(kernel.parse_cpu_list("0-2,4,6-7"), [0, 1, 2, 4, 6, 7])
        self.assertEqual(kernel.parse_cpu_list("0-1000", limit=4), [0, 1, 2, 3])

    def test_cpu_topology_and_cpuidle_use_kernel_sysfs_values(self):
        import tempfile
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.write_fixture(root, "online", "0-1")
            for cpu, core in ((0, 0), (1, 1)):
                self.write_fixture(root, f"cpu{cpu}/topology/physical_package_id", "0")
                self.write_fixture(root, f"cpu{cpu}/topology/core_id", str(core))
                self.write_fixture(root, f"cpu{cpu}/topology/thread_siblings_list", str(cpu))
            self.write_fixture(root, "cpu0/cpuidle/state0/name", "POLL")
            self.write_fixture(root, "cpu0/cpuidle/state0/latency", "0")
            self.write_fixture(root, "cpu0/cpuidle/state0/usage", "19")
            rows = kernel.collect_cpu_topology(root)
            self.assertEqual([row["cpu"] for row in rows], [0, 1])
            self.assertEqual(rows[1]["topology"]["core_id"], "1")
            self.assertEqual(rows[0]["cpuidle"][0]["usage"], "19")

    def test_thermal_zones_convert_temperature_and_report_trip_points(self):
        import tempfile
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.write_fixture(root, "thermal_zone0/type", "x86_pkg_temp")
            self.write_fixture(root, "thermal_zone0/temp", "42000")
            self.write_fixture(root, "thermal_zone0/trip_point_0_temp", "95000")
            self.write_fixture(root, "thermal_zone0/trip_point_0_type", "critical")
            self.write_fixture(root, "cooling_device0/type", "Processor")
            self.write_fixture(root, "cooling_device0/cur_state", "2")
            self.write_fixture(root, "cooling_device0/max_state", "5")
            result = kernel.collect_thermal(root)
            self.assertEqual(result["zones"][0]["temperature_c"], 42.0)
            self.assertEqual(result["zones"][0]["trip_points"][0]["type"], "critical")
            self.assertEqual(result["cooling_devices"][0]["cur_state"], "2")

    def test_powercap_reads_energy_and_constraints(self):
        import tempfile
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.write_fixture(root, "intel-rapl/intel-rapl:0/name", "package-0")
            self.write_fixture(root, "intel-rapl/intel-rapl:0/energy_uj", "123456")
            self.write_fixture(root, "intel-rapl/intel-rapl:0/max_energy_range_uj", "999999")
            self.write_fixture(root, "intel-rapl/intel-rapl:0/constraint_0_name", "long_term")
            self.write_fixture(root, "intel-rapl/intel-rapl:0/constraint_0_power_limit_uw", "65000000")
            result = kernel.collect_powercap(root)
            self.assertEqual(len(result), 1)
            self.assertEqual(result[0]["energy_uj"], "123456")
            self.assertEqual(result[0]["constraints"][0]["power_limit_uw"], "65000000")

    def test_storage_inventory_reads_capacity_and_queue_geometry(self):
        import tempfile
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.write_fixture(root, "nvme0n1/size", "2097152")
            self.write_fixture(root, "nvme0n1/queue/logical_block_size", "512")
            self.write_fixture(root, "nvme0n1/queue/rotational", "0")
            self.write_fixture(root, "nvme0n1/queue/scheduler", "[none] mq-deadline")
            result = kernel.collect_storage(root)
            self.assertEqual(result[0]["capacity_bytes"], 1073741824)
            self.assertEqual(result[0]["queue"]["rotational"], "0")
            self.assertEqual(result[0]["queue"]["logical_block_size"], "512")

    def test_iio_and_pmu_inventory_uses_allowlisted_attributes(self):
        import tempfile
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            iio = root / "iio"
            pmu = root / "pmu"
            self.write_fixture(iio, "iio:device0/name", "board-thermistor")
            self.write_fixture(iio, "iio:device0/in_temp0_input", "42500")
            self.write_fixture(iio, "iio:device0/in_temp0_scale", "0.001")
            self.write_fixture(iio, "iio:device0/serial_number", "must-not-be-read")
            self.write_fixture(pmu, "cpu/type", "4")
            self.write_fixture(pmu, "cpu/cpus", "0-3")
            self.write_fixture(pmu, "cpu/events/cache-misses", "event=0x2e,umask=0x41")
            iio_rows = kernel.collect_iio_devices(iio)
            pmu_rows = kernel.collect_pmu_inventory(pmu)
            self.assertEqual(iio_rows[0]["attributes"]["in_temp0_input"], "42500")
            self.assertNotIn("serial_number", iio_rows[0]["attributes"])
            self.assertEqual(pmu_rows[0]["events"]["cache-misses"], "event=0x2e,umask=0x41")

    def test_iommu_group_membership_is_only_enumerated(self):
        import tempfile
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            group = root / "7"
            device = root / "device"
            self.write_fixture(device, "vendor", "0x8086")
            self.write_fixture(device, "device", "0x1234")
            (group / "devices").mkdir(parents=True)
            (group / "devices" / "0000:00:02.0").symlink_to(device)
            result = kernel.collect_iommu_groups(root)
            self.assertEqual(result[0]["group"], "7")
            self.assertEqual(result[0]["devices"][0]["vendor"], "0x8086")

    def test_numa_inventory_reads_node_cpu_lists(self):
        import tempfile
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.write_fixture(root, "node0/cpulist", "0-3")
            self.write_fixture(root, "node0/distance", "10 20")
            self.write_fixture(root, "node0/meminfo", "Node 0 MemTotal: 1024 kB")
            result = kernel.collect_numa(root)
            self.assertEqual(result[0]["cpulist"], "0-3")
            self.assertEqual(result[0]["distance"], "10 20")

    def test_proc_counter_parser_maps_counts_to_cpu_headers(self):
        parsed = kernel.parse_proc_counter_table(
            "           CPU0       CPU1\n"
            "  16:         10          2 IO-APIC 16-fasteoi ahci\n"
        )
        self.assertEqual(parsed[0]["counts"], {"CPU0": 10, "CPU1": 2})
        self.assertEqual(parsed[0]["total"], 12)
        self.assertIn("ahci", parsed[0]["description"])

    def test_pressure_and_nvme_collectors_are_read_only(self):
        import tempfile
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.write_fixture(root, "pressure/cpu", "some avg10=0.01 avg60=0.02 total=100")
            self.write_fixture(root, "nvme/nvme0/model", "Example NVMe")
            self.write_fixture(root, "nvme/nvme0/firmware_rev", "1.2")
            self.write_fixture(root, "nvme/nvme0/serial", "sensitive")
            pressure = kernel.collect_pressure(root / "pressure")
            nvme = kernel.collect_nvme_controllers(root / "nvme")
            self.assertIn("avg10", pressure["cpu"])
            self.assertEqual(nvme[0]["model"], "Example NVMe")
            self.assertNotIn("serial", nvme[0])

    def test_aggregator_has_stable_hardware_family_keys(self):
        import tempfile
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            result = kernel.collect_kernel_hardware({
                "cpu": root / "cpu", "thermal": root / "thermal",
                "powercap": root / "powercap", "block": root / "block",
                "nvme": root / "nvme", "power_supply": root / "power",
                "iio": root / "iio", "pmu": root / "pmu",
                "buses": {"PCI": root / "pci"}, "iommu": root / "iommu",
                "numa": root / "numa", "interrupts": root / "interrupts",
                "softirqs": root / "softirqs", "pressure": root / "pressure",
                "kernel_release": "test", "drm": root / "drm",
            })
            for key in ("cpu_topology", "thermal", "powercap", "storage", "nvme",
                        "power_supplies", "iio", "pmus", "buses", "iommu_groups",
                        "numa", "interrupts", "pressure", "kernel_environment",
                        "display_connectors"):
                self.assertIn(key, result)
            self.assertTrue(result["read_only"])
