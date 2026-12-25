#!/usr/bin/env python3
"""Tests for VAIN's extended read-only Linux kernel driver inventory."""
import tempfile
import unittest
from pathlib import Path
from flash_vain_driver_inventory import collect_driver_inventory
import flash_vain_viewer_root as root_helper
from unittest import mock

class DriverInventoryTests(unittest.TestCase):
    def write(self,root,relative,value=""):
        path=root/relative
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(value,encoding="utf-8")
        return path

    def test_reports_loaded_and_kernel_available_telemetry_drivers(self):
        with tempfile.TemporaryDirectory() as temporary:
            base=Path(temporary); sysroot=base/"sys"; modules=base/"lib"/"modules"
            (sysroot/"module"/"coretemp").mkdir(parents=True)
            self.write(modules,"6.12-test/modules.dep",
                "kernel/drivers/hwmon/coretemp.ko:\n"
                "kernel/drivers/hwmon/k10temp.ko:\n"
                "kernel/drivers/hwmon/drivetemp.ko:\n")
            result=collect_driver_inventory(sys_root=sysroot,modules_root=modules,
                                             kernel_release="6.12-test")
        catalog=result["telemetry_modules"]
        self.assertTrue(catalog["coretemp"]["loaded"])
        self.assertTrue(catalog["coretemp"]["available"])
        self.assertFalse(catalog["k10temp"]["loaded"])
        self.assertTrue(catalog["k10temp"]["available"])
        self.assertFalse(catalog["nct6775"]["available"])

    def test_reports_bound_pci_and_usb_drivers_without_reading_identifiers(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)/"sys"
            pci=root/"bus"/"pci"/"drivers"/"nvme"
            usb=root/"bus"/"usb"/"drivers"/"usbhid"
            (pci/"0000:01:00.0").mkdir(parents=True)
            (usb/"1-1:1.0").mkdir(parents=True)
            result=collect_driver_inventory(sys_root=root,modules_root=Path("/nonexistent"),
                                             kernel_release="test")
        bus_map={item["bus"]:item for item in result["bus_drivers"]}
        pci_driver=next(item for item in bus_map["pci"]["drivers"] if item["name"]=="nvme")
        usb_driver=next(item for item in bus_map["usb"]["drivers"] if item["name"]=="usbhid")
        self.assertEqual(pci_driver["bound_device_count"],1)
        self.assertEqual(usb_driver["bound_device_count"],1)
        self.assertNotIn("serial",str(result).lower())

    def test_module_catalog_is_bounded_and_stable(self):
        result=collect_driver_inventory(sys_root=Path("/nonexistent"),
            modules_root=Path("/nonexistent"),kernel_release="test")
        self.assertTrue(result["read_only"])
        self.assertGreaterEqual(len(result["telemetry_modules"]),15)
        self.assertLessEqual(len(result["telemetry_modules"]),64)

    def test_telemetry_module_loader_rejects_non_allowlisted_module(self):
        with mock.patch.object(root_helper.os, "geteuid", return_value=0):
            result=root_helper.load_telemetry_driver("arbitrary_kernel_module")
        self.assertFalse(result["success"])
        self.assertIn("allow-list", result["error"])

    def test_cpu_telemetry_module_is_vendor_gated(self):
        with (
            mock.patch.object(root_helper.os, "geteuid", return_value=0),
            mock.patch.object(root_helper, "cpu_identity", return_value=("AuthenticAMD", 25)),
            mock.patch.object(root_helper.shutil, "which", return_value="/sbin/modprobe") as which,
        ):
            result=root_helper.load_telemetry_driver("coretemp")
        self.assertFalse(result["success"])
        self.assertIn("requires CPU vendor", result["error"])
        which.assert_not_called()

if __name__=="__main__":
    unittest.main()
