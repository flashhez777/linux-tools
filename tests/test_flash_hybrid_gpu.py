import tempfile
import unittest
from pathlib import Path

import flash_hybrid_gpu as hybrid


class HybridGpuTests(unittest.TestCase):
    def make_pci_device(self, root, bdf, vendor, device, class_id, driver=None):
        path = root / bdf
        path.mkdir(parents=True)
        (path / "vendor").write_text(vendor + "\n", encoding="ascii")
        (path / "device").write_text(device + "\n", encoding="ascii")
        (path / "class").write_text(class_id + "\n", encoding="ascii")
        (path / "boot_vga").write_text("1\n" if bdf.endswith("02.0") else "0\n", encoding="ascii")
        if driver:
            target = root.parent / "drivers" / driver
            target.mkdir(parents=True, exist_ok=True)
            (path / "driver").symlink_to(target)

    def test_detects_real_intel_host_gpu_without_fabricating_nvidia(self):
        with tempfile.TemporaryDirectory() as tmp:
            pci = Path(tmp) / "pci"
            pci.mkdir()
            self.make_pci_device(pci, "0000:00:02.0", "0x8086", "0x46a6", "0x030000", "i915")
            devices = hybrid.detect_pci_display_devices(pci)
        self.assertEqual(len(devices), 1)
        self.assertEqual(devices[0]["vendor"], "intel")
        self.assertEqual(devices[0]["driver"], "i915")
        self.assertFalse(any(item["vendor"] == "nvidia" for item in devices))

    def test_detects_nvidia_only_when_real_pci_vendor_is_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            pci = Path(tmp) / "pci"
            pci.mkdir()
            self.make_pci_device(pci, "0000:01:00.0", "0x10de", "0x2684", "0x030200", "nouveau")
            devices = hybrid.detect_pci_display_devices(pci)
        self.assertEqual(devices[0]["vendor"], "nvidia")
        self.assertEqual(devices[0]["driver"], "nouveau")

    def test_parses_qemu_3d_and_2d_virtio_devices(self):
        help_text = 'name "virtio-vga", bus PCI\nname "virtio-vga-gl", bus PCI\nname "virtio-gpu-pci", bus PCI\n'
        self.assertEqual(hybrid.parse_qemu_device_names(help_text),
                         {"virtio-vga", "virtio-vga-gl", "virtio-gpu-pci"})

    def test_parses_qemu_display_backends(self):
        text = "Available display backends:\ngtk\nsdl\nnone\n"
        self.assertEqual(hybrid.parse_display_backends(text), {"gtk", "sdl", "none"})

    def test_selects_3d_only_when_qemu_exposes_gl_device_and_gui_backend(self):
        selection = hybrid.select_graphics_mode({"virtio-vga", "virtio-vga-gl"}, {"gtk", "sdl"}, enable_3d=True)
        self.assertEqual(selection, {"device": "virtio-vga-gl", "display": "gtk,gl=on", "mode": "virgl-3d"})

    def test_refuses_3d_when_qemu_lacks_gl_device(self):
        with self.assertRaisesRegex(RuntimeError, "3D VirtIO GPU"):
            hybrid.select_graphics_mode({"virtio-vga"}, {"gtk"}, enable_3d=True)

    def test_refuses_graphics_when_no_gui_backend_is_available(self):
        with self.assertRaisesRegex(RuntimeError, "GTK or SDL"):
            hybrid.select_graphics_mode({"virtio-vga-gl"}, set(), enable_3d=True)

    def test_2d_fallback_does_not_claim_3d(self):
        selection = hybrid.select_graphics_mode({"virtio-vga"}, {"gtk"}, enable_3d=False)
        self.assertEqual(selection, {"device": "virtio-vga", "display": "gtk", "mode": "virtio-2d"})

    def test_builds_qemu_command_with_virtio_not_nvidia_hardware(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            command = hybrid.build_qemu_command(
                qemu_binary="/usr/bin/qemu-system-x86_64", vm_name="kali-test",
                disk_path=root / "disk.qcow2", iso_path=root / "install.iso",
                memory_mib=4096, cpus=2, kvm_available=True,
                graphics={"device": "virtio-vga-gl", "display": "gtk,gl=on", "mode": "virgl-3d"},
            )
        self.assertIn("-accel", command)
        self.assertIn("kvm", command)
        self.assertIn("virtio-vga-gl", command)
        self.assertIn("gtk,gl=on", command)
        self.assertFalse(any("10de" in item.lower() or "nvidia" in item.lower() for item in command))

    def test_uses_tcg_when_kvm_is_not_available(self):
        command = hybrid.build_qemu_command(
            qemu_binary="qemu-system-x86_64", vm_name="guest", disk_path="/tmp/disk.qcow2",
            iso_path=None, memory_mib=2048, cpus=2, kvm_available=False,
            graphics={"device": "virtio-vga", "display": "gtk", "mode": "virtio-2d"},
        )
        self.assertIn("tcg,thread=multi", command)
        self.assertIn("max", command)

    def test_rejects_qemu_drive_paths_with_option_delimiters(self):
        with self.assertRaisesRegex(ValueError, "cannot contain commas"):
            hybrid.build_qemu_command(
                qemu_binary="qemu-system-x86_64", vm_name="guest", disk_path="/tmp/a,b.qcow2",
                iso_path=None, memory_mib=2048, cpus=2, kvm_available=False,
                graphics={"device": "virtio-vga", "display": "gtk", "mode": "virtio-2d"},
            )

    def test_vm_name_rejects_path_traversal(self):
        for name in ("../nvidia", "/tmp/vm", "a/b", "..", ""):
            with self.subTest(name=name), self.assertRaises(ValueError):
                hybrid.validate_vm_name(name)

    def test_vm_name_accepts_safe_names(self):
        self.assertEqual(hybrid.validate_vm_name("kali-test_01"), "kali-test_01")

    def test_creates_disk_without_overwriting_existing_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            disk = Path(tmp) / "disk.qcow2"
            calls = []
            hybrid.ensure_vm_disk(
                disk, 32, qemu_img="/usr/bin/qemu-img",
                runner=lambda args, **kwargs: calls.append(args),
            )
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0][-2:], [str(disk), "32G"])
            disk.write_bytes(b"existing")
            hybrid.ensure_vm_disk(
                disk, 64, qemu_img="/usr/bin/qemu-img",
                runner=lambda *args, **kwargs: self.fail("must not overwrite"),
            )
            self.assertEqual(disk.read_bytes(), b"existing")

    def test_status_never_reports_nvidia_offload_for_virtio_backend(self):
        report = hybrid.build_status_report(
            host_gpus=[{"vendor": "intel", "driver": "i915"}],
            qemu_binary="/usr/bin/qemu-system-x86_64",
            qemu_devices={"virtio-vga-gl"}, display_backends={"gtk"},
            kvm_available=True, renderer="Mesa Intel UHD Graphics",
        )
        self.assertEqual(report["gpu_backend"], "virtio-gpu (VirGL 3D virtualization)")
        self.assertFalse(report["creates_nvidia_pci_device"])
        self.assertFalse(report["nvidia_prime_offload"])
        self.assertEqual(report["host_gpus"][0]["vendor"], "intel")


if __name__ == "__main__":
    unittest.main()
