#!/usr/bin/env python3
"""Regression tests for the expanded USB and HID/input inventory."""
import tempfile
import unittest
from pathlib import Path
from flash_vain_viewer_kernel import collect_hid_input_inventory, collect_usb_inventory

class ExpandedInventoryTests(unittest.TestCase):
    def write(self,root,relative,content):
        path=root/relative
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(content,encoding="utf-8")
        return path

    def test_usb_inventory_reads_descriptors_and_interface_drivers_without_serials(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            self.write(root,"1-1/idVendor","045e\n")
            self.write(root,"1-1/idProduct","028e\n")
            self.write(root,"1-1/product","Xbox Controller\n")
            self.write(root,"1-1/manufacturer","Example Vendor\n")
            self.write(root,"1-1/speed","12\n")
            self.write(root,"1-1/bDeviceClass","00\n")
            self.write(root,"1-1/serial","PRIVATE-SERIAL\n")
            self.write(root,"1-1:1.0/bInterfaceClass","03\n")
            self.write(root,"1-1:1.0/interface","Human Interface Device\n")
            result=collect_usb_inventory(root)
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]["attributes"]["product"],"Xbox Controller")
        self.assertEqual(result[0]["attributes"]["idVendor"],"045e")
        self.assertEqual(result[0]["interfaces"][0]["bInterfaceClass"],"03")
        self.assertNotIn("PRIVATE-SERIAL",str(result))
        self.assertNotIn("serial",str(result).lower())

    def test_hid_and_input_inventory_omits_phys_and_uniq(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            self.write(root,"hid/0003:045E:028E/uevent",
                "HID_ID=0003:0000045E:0000028E\nHID_NAME=Example Gamepad\n"
                "HID_PHYS=usb-private-path\nHID_UNIQ=PRIVATE-UNIQUE-ID\n"
                "HID_MODALIAS=hid:b0003g0001v0000045Ep0000028E\n")
            self.write(root,"input/input0/name","Example Gamepad\n")
            self.write(root,"input/input0/id/bustype","0003\n")
            self.write(root,"input/input0/id/vendor","045e\n")
            self.write(root,"input/input0/id/product","028e\n")
            self.write(root,"input/input0/id/version","0114\n")
            self.write(root,"input/input0/capabilities/ev","1f\n")
            self.write(root,"input/input0/capabilities/key","100000 0 0\n")
            self.write(root,"input/input0/phys","PRIVATE-PHYSICAL-PATH\n")
            self.write(root,"input/input0/uniq","PRIVATE-UNIQUE-ID\n")
            result=collect_hid_input_inventory(root/"hid",root/"input")
        self.assertEqual(result["hid_devices"][0]["hid_name"],"Example Gamepad")
        self.assertEqual(result["input_devices"][0]["id"]["vendor"],"045e")
        self.assertIn("key",result["input_devices"][0]["capabilities"])
        self.assertNotIn("PRIVATE-UNIQUE-ID",str(result))
        self.assertNotIn("PRIVATE-PHYSICAL-PATH",str(result))

    def test_usb_limit_is_enforced(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            for index in range(10):
                self.write(root,f"1-{index+1}/product",f"USB device {index}\n")
            result=collect_usb_inventory(root,limit=3)
        self.assertEqual(len(result),3)

if __name__=="__main__":
    unittest.main()
