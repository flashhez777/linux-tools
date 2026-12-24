import hashlib
import json
import tempfile
import unittest
from unittest.mock import patch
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
        with self.assertRaisesRegex(RuntimeError, "GTK/SDL"):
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


    def _fake_systemctl_runner(self, calls):
        def run(command, **kwargs):
            calls.append(command)
            return hybrid.subprocess.CompletedProcess(command, 0, "active\n", "")
        return run

    def test_autostart_unit_runs_after_graphical_login_and_uses_virtio(self):
        with tempfile.TemporaryDirectory() as tmp:
            unit = hybrid.render_user_autostart_unit(
                vm_name="kali-guest", vm_root=Path(tmp) / "vm root",
                manager_binary="/usr/local/bin/flash-hybrid-gpu",
                memory_mib=8192, cpus=6, no_3d=False,
            )
        self.assertIn("After=graphical-session.target", unit)
        self.assertIn("PartOf=graphical-session.target", unit)
        self.assertIn("WantedBy=graphical-session.target", unit)
        self.assertIn("flash-hybrid-gpu", unit)
        self.assertIn("--memory-mib", unit)
        self.assertIn("8192", unit)
        self.assertNotIn("nvidia", unit.lower())
        self.assertNotIn("Restart=always", unit)

    def test_autostart_unit_quotes_paths_and_selects_2d_when_requested(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'VM "storage"'
            unit = hybrid.render_user_autostart_unit(
                vm_name="kali", vm_root=root,
                manager_binary="/usr/local/bin/flash-hybrid-gpu",
                no_3d=True,
            )
        self.assertIn('\\"storage\\"', unit)
        self.assertIn("--no-3d", unit)

    def test_autostart_install_requires_an_existing_guest_disk(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(hybrid.os, "geteuid", return_value=1000):
                with self.assertRaisesRegex(RuntimeError, "Guest disk is missing"):
                    hybrid.install_user_autostart(
                        vm_name="kali", vm_root=tmp, config_home=Path(tmp) / "config",
                        manager_binary="/usr/local/bin/flash-hybrid-gpu",
                        systemctl_binary="/usr/bin/systemctl",
                        runner=lambda *args, **kwargs: self.fail("systemctl must not run"),
                    )

    def test_autostart_install_enables_and_starts_inside_graphical_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "vms"
            disk = root / "kali" / "disk.qcow2"
            disk.parent.mkdir(parents=True)
            disk.write_bytes(b"qcow2-test")
            config = Path(tmp) / "config"
            calls = []
            environment = {
                "DISPLAY": ":0",
                "XDG_RUNTIME_DIR": "/run/user/1000",
                "XAUTHORITY": "/tmp/xauthority",
            }
            with patch.object(hybrid.os, "geteuid", return_value=1000):
                result = hybrid.install_user_autostart(
                    vm_name="kali", vm_root=root, config_home=config,
                    manager_binary="/usr/local/bin/flash-hybrid-gpu",
                    systemctl_binary="/usr/bin/systemctl",
                    environment=environment, runner=self._fake_systemctl_runner(calls),
                )
            unit = (config / "systemd" / "user" / "flash-hybrid-gpu-kali.service").read_text()
        self.assertTrue(result["enabled"])
        self.assertTrue(result["started_now"])
        self.assertIn(["/usr/bin/systemctl", "--user", "daemon-reload"], calls)
        self.assertIn(["/usr/bin/systemctl", "--user", "import-environment", "DISPLAY", "XAUTHORITY", "XDG_RUNTIME_DIR"], calls)
        self.assertIn(["/usr/bin/systemctl", "--user", "enable", "flash-hybrid-gpu-kali.service"], calls)
        self.assertIn(["/usr/bin/systemctl", "--user", "start", "flash-hybrid-gpu-kali.service"], calls)
        self.assertIn("graphical-session.target", unit)

    def test_autostart_install_defers_start_without_a_graphical_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "vms"
            disk = root / "kali" / "disk.qcow2"
            disk.parent.mkdir(parents=True)
            disk.write_bytes(b"qcow2-test")
            calls = []
            with patch.object(hybrid.os, "geteuid", return_value=1000):
                result = hybrid.install_user_autostart(
                    vm_name="kali", vm_root=root, config_home=Path(tmp) / "config",
                    manager_binary="/usr/local/bin/flash-hybrid-gpu",
                    systemctl_binary="/usr/bin/systemctl",
                    environment={}, runner=self._fake_systemctl_runner(calls),
                )
        self.assertFalse(result["started_now"])
        self.assertFalse(any(command[-2] == "start" for command in calls if len(command) >= 3))
        self.assertTrue(any("enable" in command for command in calls))

    def test_autostart_install_refuses_to_overwrite_unowned_unit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "vms"
            disk = root / "kali" / "disk.qcow2"
            disk.parent.mkdir(parents=True)
            disk.write_bytes(b"qcow2-test")
            config = Path(tmp) / "config"
            unit_path = config / "systemd" / "user" / "flash-hybrid-gpu-kali.service"
            unit_path.parent.mkdir(parents=True)
            unit_path.write_text("[Unit]\nDescription=User service\n")
            with patch.object(hybrid.os, "geteuid", return_value=1000):
                with self.assertRaisesRegex(RuntimeError, "unowned systemd unit"):
                    hybrid.install_user_autostart(
                        vm_name="kali", vm_root=root, config_home=config,
                        manager_binary="/usr/local/bin/flash-hybrid-gpu",
                        systemctl_binary="/usr/bin/systemctl",
                        runner=lambda *args, **kwargs: self.fail("systemctl must not run"),
                    )
            self.assertEqual(unit_path.read_text(), "[Unit]\nDescription=User service\n")

    def test_autostart_remove_disables_and_removes_only_owned_unit(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "config"
            unit_path = config / "systemd" / "user" / "flash-hybrid-gpu-kali.service"
            unit_path.parent.mkdir(parents=True)
            unit_path.write_text(hybrid.render_user_autostart_unit(
                vm_name="kali", vm_root=Path(tmp) / "vms",
                manager_binary="/usr/local/bin/flash-hybrid-gpu",
            ))
            calls = []
            with patch.object(hybrid.os, "geteuid", return_value=1000):
                result = hybrid.remove_user_autostart(
                    vm_name="kali", config_home=config,
                    systemctl_binary="/usr/bin/systemctl",
                    runner=self._fake_systemctl_runner(calls),
                )
            self.assertTrue(result["removed"])
            self.assertFalse(unit_path.exists())
        self.assertIn(["/usr/bin/systemctl", "--user", "disable", "--now", "flash-hybrid-gpu-kali.service"], calls)
        self.assertIn(["/usr/bin/systemctl", "--user", "daemon-reload"], calls)

    def test_autostart_remove_refuses_to_delete_unowned_unit(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "config"
            unit_path = config / "systemd" / "user" / "flash-hybrid-gpu-kali.service"
            unit_path.parent.mkdir(parents=True)
            unit_path.write_text("[Unit]\nDescription=Foreign service\n")
            with patch.object(hybrid.os, "geteuid", return_value=1000):
                with self.assertRaisesRegex(RuntimeError, "unowned systemd unit"):
                    hybrid.remove_user_autostart(
                        vm_name="kali", config_home=config,
                        systemctl_binary="/usr/bin/systemctl",
                        runner=lambda *args, **kwargs: self.fail("systemctl must not run"),
                    )
            self.assertTrue(unit_path.exists())

    def test_autostart_status_reports_unit_and_systemd_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "config"
            unit_path = config / "systemd" / "user" / "flash-hybrid-gpu-kali.service"
            unit_path.parent.mkdir(parents=True)
            unit_path.write_text(hybrid.render_user_autostart_unit(
                vm_name="kali", vm_root=Path(tmp) / "vms",
                manager_binary="/usr/local/bin/flash-hybrid-gpu",
            ))
            states = {"is-enabled": "enabled\n", "is-active": "active\n"}
            calls = []
            def fake_run(command, **kwargs):
                calls.append(command)
                state = command[-2]
                return hybrid.subprocess.CompletedProcess(command, 0, states[state], "")
            result = hybrid.user_autostart_status(
                vm_name="kali", config_home=config,
                systemctl_binary="/usr/bin/systemctl", runner=fake_run,
            )
        self.assertTrue(result["unit_file_present"])
        self.assertTrue(result["enabled"])
        self.assertTrue(result["active"])
        self.assertEqual(result["enable_state"], "enabled")
        self.assertEqual(result["active_state"], "active")

    def test_systemd_argument_escaping_rejects_line_breaks(self):
        with self.assertRaisesRegex(ValueError, "line breaks"):
            hybrid.systemd_quote_argument("bad\nvalue")



    def _fake_kali_archive_runner(self, archive_bytes=b"official-archive", extracted_files=("kali.qcow2",), qemu_info=None):
        def run(command, **kwargs):
            if Path(command[0]).name == "curl":
                output = Path(command[command.index("--output") + 1])
                output.write_bytes(archive_bytes)
                return hybrid.subprocess.CompletedProcess(command, 0, "", "")
            if Path(command[0]).name in {"7zz", "7z"}:
                output_dir = Path(next(item[2:] for item in command if item.startswith("-o")))
                output_dir.mkdir(parents=True, exist_ok=True)
                for filename in extracted_files:
                    path = output_dir / filename
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(b"qcow2-image-data")
                return hybrid.subprocess.CompletedProcess(command, 0, "", "")
            if Path(command[0]).name == "qemu-img" and command[1:3] == ["info", "--output=json"]:
                info = qemu_info or {"format": "qcow2", "virtual-size": 85899345920}
                return hybrid.subprocess.CompletedProcess(command, 0, json.dumps(info), "")
            return hybrid.subprocess.CompletedProcess(command, 1, "", "unexpected command")
        return run

    def test_bootstrap_downloads_checksums_and_extracts_official_kali_qemu_disk(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            disk = root / "kali-guest" / "disk.qcow2"
            archive = b"official-archive"
            digest = hashlib.sha256(archive).hexdigest()
            with patch.object(hybrid.shutil, "which", side_effect=lambda name: f"/usr/bin/{name}" if name in {"curl", "7zz"} else None):
                result = hybrid.download_kali_qemu_image(
                    disk,
                    cache_dir=root / "cache",
                    qemu_img="/usr/bin/qemu-img",
                    expected_sha256=digest,
                    runner=self._fake_kali_archive_runner(archive_bytes=archive),
                )
            self.assertTrue(disk.is_file())
            self.assertEqual(disk.read_bytes(), b"qcow2-image-data")
            self.assertTrue(result["verified_checksum"])
            self.assertEqual(result["sha256"], digest)
            self.assertTrue(result["downloaded_archive"])
            self.assertEqual(result["virtual_size"], 85899345920)
            self.assertTrue((root / "cache" / hybrid.KALI_QEMU_ARCHIVE_NAME).is_file())

    def test_bootstrap_preserves_existing_guest_disk_without_network_or_extraction(self):
        with tempfile.TemporaryDirectory() as tmp:
            disk = Path(tmp) / "kali" / "disk.qcow2"
            disk.parent.mkdir()
            disk.write_bytes(b"existing-user-data")
            result = hybrid.download_kali_qemu_image(
                disk, cache_dir=Path(tmp) / "cache", qemu_img="/usr/bin/qemu-img",
                runner=lambda *args, **kwargs: self.fail("existing disk must not be replaced"),
            )
            self.assertFalse(result["downloaded_archive"])
            self.assertEqual(disk.read_bytes(), b"existing-user-data")

    def test_bootstrap_rejects_bad_official_archive_checksum(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            disk = root / "kali" / "disk.qcow2"
            archive = b"tampered-archive"
            with patch.object(hybrid.shutil, "which", side_effect=lambda name: f"/usr/bin/{name}" if name in {"curl", "7zz"} else None):
                with self.assertRaisesRegex(RuntimeError, "SHA-256 verification failed"):
                    hybrid.download_kali_qemu_image(
                        disk, cache_dir=root / "cache", qemu_img="/usr/bin/qemu-img",
                        expected_sha256="0" * 64,
                        runner=self._fake_kali_archive_runner(archive_bytes=archive),
                    )
            self.assertFalse(disk.exists())
            self.assertFalse((root / "cache" / hybrid.KALI_QEMU_ARCHIVE_NAME).exists())

    def test_bootstrap_refuses_archive_without_exactly_one_qcow2(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = b"official-archive"
            digest = hashlib.sha256(archive).hexdigest()
            with patch.object(hybrid.shutil, "which", side_effect=lambda name: f"/usr/bin/{name}" if name in {"curl", "7zz"} else None):
                with self.assertRaisesRegex(RuntimeError, "exactly one QCOW2"):
                    hybrid.download_kali_qemu_image(
                        root / "kali" / "disk.qcow2", cache_dir=root / "cache",
                        qemu_img="/usr/bin/qemu-img", expected_sha256=digest,
                        runner=self._fake_kali_archive_runner(archive_bytes=archive, extracted_files=("readme.txt",)),
                    )
            self.assertFalse((root / "kali" / "disk.qcow2").exists())

    def test_bootstrap_refuses_ambiguous_multiple_qcow2_members(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = b"official-archive"
            digest = hashlib.sha256(archive).hexdigest()
            with patch.object(hybrid.shutil, "which", side_effect=lambda name: f"/usr/bin/{name}" if name in {"curl", "7zz"} else None):
                with self.assertRaisesRegex(RuntimeError, "exactly one QCOW2"):
                    hybrid.download_kali_qemu_image(
                        root / "kali" / "disk.qcow2", cache_dir=root / "cache",
                        qemu_img="/usr/bin/qemu-img", expected_sha256=digest,
                        runner=self._fake_kali_archive_runner(
                            archive_bytes=archive,
                            extracted_files=("one.qcow2", "nested/two.qcow2"),
                        ),
                    )
            self.assertFalse((root / "kali" / "disk.qcow2").exists())

    def test_bootstrap_rejects_non_qcow2_image_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = b"official-archive"
            digest = hashlib.sha256(archive).hexdigest()
            with patch.object(hybrid.shutil, "which", side_effect=lambda name: f"/usr/bin/{name}" if name in {"curl", "7zz"} else None):
                with self.assertRaisesRegex(RuntimeError, "not a valid QCOW2"):
                    hybrid.download_kali_qemu_image(
                        root / "kali" / "disk.qcow2", cache_dir=root / "cache",
                        qemu_img="/usr/bin/qemu-img", expected_sha256=digest,
                        runner=self._fake_kali_archive_runner(
                            archive_bytes=archive, qemu_info={"format": "raw", "virtual-size": 1024},
                        ),
                    )
            self.assertFalse((root / "kali" / "disk.qcow2").exists())

    def test_bootstrap_uses_pinned_official_kali_qemu_url_and_digest(self):
        self.assertIn("kali-linux-2026.3-qemu-amd64.7z", hybrid.KALI_QEMU_ARCHIVE_URL)
        self.assertIn("archive.kali.org", hybrid.KALI_QEMU_ARCHIVE_URL)
        self.assertEqual(len(hybrid.KALI_QEMU_ARCHIVE_SHA256), 64)
        self.assertTrue(all(char in "0123456789abcdef" for char in hybrid.KALI_QEMU_ARCHIVE_SHA256))



    def test_run_without_iso_bootstraps_prebuilt_kali_before_starting_qemu(self):
        import argparse
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            disk_root = root / "vms"
            def bootstrap(disk_path, **kwargs):
                disk_path.parent.mkdir(parents=True, exist_ok=True)
                disk_path.write_bytes(b"verified-kali-disk")
                return {"path": str(disk_path), "verified_checksum": True, "downloaded_archive": True}
            status = {
                "qemu_binary": "/usr/bin/qemu-system-x86_64",
                "kvm_available": True,
                "host_gl_software_renderer": False,
                "host_gl_renderer": "Mesa Intel UHD",
            }
            qemu = {
                "devices": {"virtio-vga-gl"},
                "display_backends": {"gtk"},
            }
            args = argparse.Namespace(
                name="kali-guest", vm_root=disk_root, iso=None,
                disk_gb=64, memory_mib=4096, cpus=4, no_3d=False,
            )
            completed = hybrid.subprocess.CompletedProcess(["qemu"], 0, "", "")
            with patch.object(hybrid.os, "geteuid", return_value=1000), \
                 patch.object(hybrid, "_require_graphical_session"), \
                 patch.object(hybrid, "collect_status", return_value=status), \
                 patch.object(hybrid, "qemu_runtime_inventory", return_value=qemu), \
                 patch.object(hybrid, "_total_memory_mib", return_value=16384), \
                 patch.object(hybrid.shutil, "which", return_value="/usr/bin/qemu-img"), \
                 patch.object(hybrid, "download_kali_qemu_image", side_effect=bootstrap) as download, \
                 patch.object(hybrid.subprocess, "run", return_value=completed) as qemu_run, \
                 contextlib.redirect_stdout(io.StringIO()):
                result = hybrid.command_run(args)
            download.assert_called_once()
            self.assertEqual(result, 0)
            command = qemu_run.call_args.args[0]
            self.assertIn("virtio-vga-gl", command)
            self.assertTrue((disk_root / "kali-guest" / "disk.qcow2").is_file())



    def test_installer_waits_for_apt_locks_and_never_deletes_lock_files(self):
        installer = (Path(__file__).resolve().parents[1] / "install-flash-hybrid-gpu.sh").read_text()
        self.assertIn("APT_LOCK_TIMEOUT", installer)
        self.assertIn("wait_for_apt_locks", installer)
        self.assertIn("apt_get_with_lock_wait update", installer)
        self.assertIn('apt_get_with_lock_wait install -y --no-install-recommends', installer)
        self.assertIn("7zip", installer)
        self.assertNotIn("rm -f /var/lib/dpkg/lock", installer)
        self.assertNotIn("rm -f /var/lib/apt/lists/lock", installer)



    def test_bootstrap_subcommand_is_wired_to_bootstrap_handler(self):
        args = hybrid.build_parser().parse_args(["bootstrap", "--name", "kali-guest"])
        self.assertEqual(args.action, "bootstrap")
        self.assertEqual(args.name, "kali-guest")
        self.assertIs(args.func, hybrid.command_bootstrap)



if __name__ == "__main__":
    unittest.main()
