#!/usr/bin/env python3
"""Contract tests for the FLASH NVIDIA driver integration wrapper."""

from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import argparse
import io
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import flash_nvdriver_manager as manager
import flash_nvidia_display as nvidia_display


class NvidiaPciDiscoveryTests(unittest.TestCase):
    def make_device(self, root, bdf, vendor, device, pci_class, driver=None, boot_vga=None):
        path = Path(root) / bdf
        path.mkdir(parents=True)
        (path / "vendor").write_text(vendor, encoding="ascii")
        (path / "device").write_text(device, encoding="ascii")
        (path / "class").write_text(pci_class, encoding="ascii")
        if boot_vga is not None:
            (path / "boot_vga").write_text(str(boot_vga), encoding="ascii")
        if driver:
            driver_dir = Path(root).parent / "drivers" / driver
            driver_dir.mkdir(parents=True, exist_ok=True)
            (path / "driver").symlink_to(driver_dir)
        return path

    def test_detects_nvidia_display_and_compute_controllers_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            pci_root = Path(tmp) / "pci"
            pci_root.mkdir()
            self.make_device(pci_root, "0000:01:00.0", "0x8086", "0x46a6", "0x030000", "i915")
            self.make_device(pci_root, "0000:02:00.0", "0x1002", "0x164e", "0x030000", "amdgpu")
            self.make_device(pci_root, "0000:03:00.0", "0x10de", "0x2684", "0x030000", "nvidia")
            self.make_device(pci_root, "0000:04:00.0", "0x10de", "0x2235", "0x030200", "nvidia")

            devices = manager.detect_nvidia_devices(pci_root)
            self.assertEqual([item["pci_address"] for item in devices],
                             ["0000:03:00.0", "0000:04:00.0"])
            self.assertEqual({item["device_id"] for item in devices}, {"0x2684", "0x2235"})

    def test_no_nvidia_hardware_returns_an_empty_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            pci_root = Path(tmp) / "pci"
            pci_root.mkdir()
            self.make_device(pci_root, "0000:00:02.0", "0x8086", "0x46a6", "0x030000", "i915")
            self.assertEqual(manager.detect_nvidia_devices(pci_root), [])

    def test_kernel_config_option_parser_handles_module_builtin_disabled_and_missing(self):
        self.assertEqual(
            manager.parse_kernel_config_option("CONFIG_DRM_VKMS=m\n", "CONFIG_DRM_VKMS"),
            "m",
        )
        self.assertEqual(
            manager.parse_kernel_config_option("CONFIG_DRM_VKMS=y\n", "CONFIG_DRM_VKMS"),
            "y",
        )
        self.assertEqual(
            manager.parse_kernel_config_option("# CONFIG_DRM_VKMS is not set\n", "CONFIG_DRM_VKMS"),
            "n",
        )
        self.assertIsNone(
            manager.parse_kernel_config_option("CONFIG_DRM=y\n", "CONFIG_DRM_VKMS")
        )

    def test_kernel_config_option_status_reads_the_running_kernel_config_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "config"
            config.write_text("CONFIG_DRM_VKMS=y\n", encoding="ascii")

            status = manager.kernel_config_option_status(
                "CONFIG_DRM_VKMS", "test-kernel", config_paths=[config]
            )

        self.assertEqual(status["value"], "y")
        self.assertEqual(status["source"], str(config))

    def test_virtual_kms_status_recognizes_builtin_vkms_without_module_sysfs_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            modules = root / "modules"
            drm = root / "drm"
            config = root / "config"
            modules.mkdir()
            drm.mkdir()
            config.write_text("CONFIG_DRM_VKMS=y\n", encoding="ascii")

            platform_device = root / "platform" / "vkms" / "drm"
            driver = root / "platform" / "vkms"
            platform_device.mkdir(parents=True)
            (platform_device / "driver").symlink_to(driver)
            (drm / "card7").mkdir()
            (drm / "card7" / "device").symlink_to(platform_device)

            report = manager.virtual_kms_status(
                modules, drm, kernel_release="test-kernel", config_paths=[config]
            )

        self.assertTrue(report["module_loaded"])
        self.assertTrue(report["module_builtin"])
        self.assertEqual(report["kernel_config"]["value"], "y")
        self.assertEqual(report["devices"][0]["node"], "card7")

    def test_virtual_kms_status_reports_disabled_kernel_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            modules = root / "modules"
            drm = root / "drm"
            config = root / "config"
            modules.mkdir()
            drm.mkdir()
            config.write_text("# CONFIG_DRM_VKMS is not set\n", encoding="ascii")

            report = manager.virtual_kms_status(
                modules, drm, kernel_release="test-kernel", config_paths=[config]
            )

        self.assertEqual(report["kernel_config"]["value"], "n")
        self.assertFalse(report["module_available"])

    def test_virtual_kms_start_uses_modprobe_without_requiring_modinfo(self):
        inactive = {
            "module_loaded": False,
            "module_builtin": False,
            "kernel_config": {"value": "m", "source": "/boot/config-test"},
            "module_available": True,
            "devices": [],
        }
        active = {
            "module_loaded": True,
            "module_builtin": False,
            "kernel_config": {"value": "m", "source": "/boot/config-test"},
            "module_available": True,
            "devices": [{"node": "card7"}],
        }
        completed = subprocess.CompletedProcess(["modprobe", "vkms"], 0, "", "")
        with patch.object(manager.os, "geteuid", return_value=0), \
             patch.object(manager.shutil, "which", side_effect=lambda name: "/sbin/modprobe" if name == "modprobe" else None), \
             patch.object(manager, "virtual_kms_status", side_effect=[inactive, active]), \
             patch.object(manager.subprocess, "run", return_value=completed) as run, \
             redirect_stdout(io.StringIO()):
            result = manager.virtual_kms_command(argparse.Namespace(action="start"))

        self.assertEqual(result, 0)
        run.assert_called_once_with(
            ["/sbin/modprobe", "vkms"],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )

    def test_virtual_kms_start_does_not_try_to_load_disabled_kernel_config(self):
        disabled = {
            "module_loaded": False,
            "module_builtin": False,
            "kernel_config": {"value": "n", "source": "/boot/config-test"},
            "module_available": False,
            "devices": [],
        }
        with patch.object(manager.os, "geteuid", return_value=0), \
             patch.object(manager, "virtual_kms_status", return_value=disabled), \
             patch.object(manager.subprocess, "run") as run, \
             redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            result = manager.virtual_kms_command(argparse.Namespace(action="start"))

        self.assertEqual(result, 2)
        run.assert_not_called()

    def test_virtual_kms_start_does_not_modprobe_a_builtin_kernel_driver(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "config"
            config.write_text("CONFIG_DRM_VKMS=y\n", encoding="ascii")
            with patch.object(manager.os, "geteuid", return_value=0), \
                 patch.object(manager.subprocess, "run") as run, \
                 redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                result = manager.virtual_kms_command(
                    argparse.Namespace(action="start"),
                    kernel_release="test-kernel",
                    config_paths=[config],
                    proc_config=None,
                    modules_root=Path(tmp) / "modules",
                )

        self.assertEqual(result, 2)
        run.assert_not_called()

    def test_virtual_kms_stop_refuses_to_unload_a_builtin_driver(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "config"
            config.write_text("CONFIG_DRM_VKMS=y\n", encoding="ascii")
            module_root = root / "sys-module"
            drm_root = root / "drm"
            module_root.mkdir()
            drm_root.mkdir()
            platform_device = root / "platform" / "vkms" / "drm"
            driver = root / "platform" / "vkms"
            platform_device.mkdir(parents=True)
            (platform_device / "driver").symlink_to(driver)
            (drm_root / "card7").mkdir()
            (drm_root / "card7" / "device").symlink_to(platform_device)

            with patch.object(manager.os, "geteuid", return_value=0), \
                 patch.object(manager.subprocess, "run") as run, \
                 redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                result = manager.virtual_kms_command(
                    argparse.Namespace(action="stop"),
                    module_root=module_root,
                    drm_root=drm_root,
                    kernel_release="test-kernel",
                    config_paths=[config],
                    proc_config=None,
                    modules_root=root / "modules",
                )

        self.assertEqual(result, 2)
        run.assert_not_called()

    def test_virtual_kms_status_reports_only_vkms_device_and_not_nvidia(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            modules = root / "modules"
            drm = root / "drm"
            modules.mkdir()
            drm.mkdir()
            (modules / "vkms").mkdir()

            platform_device = root / "platform" / "vkms" / "drm"
            driver = root / "platform" / "vkms"
            platform_device.mkdir(parents=True)
            (platform_device / "driver").symlink_to(driver)
            (drm / "card7").mkdir()
            (drm / "card7" / "device").symlink_to(platform_device)

            report = manager.virtual_kms_status(modules, drm)

        self.assertTrue(report["module_loaded"])
        self.assertTrue(report["gpu_backend"].startswith("vkms"))
        self.assertFalse(report["creates_nvidia_pci_device"])
        self.assertFalse(report["nvidia_prime_offload"])
        self.assertEqual(report["devices"][0]["node"], "card7")

    def test_virtual_kms_inventory_ignores_non_vkms_drm_devices(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            drm = root / "drm"
            drm.mkdir()
            for card, driver_name in (("card0", "i915"), ("card1", "vkms")):
                device = root / "devices" / card
                driver = root / "drivers" / driver_name
                device.mkdir(parents=True)
                driver.mkdir(parents=True)
                (device / "driver").symlink_to(driver)
                (drm / card).mkdir()
                (drm / card / "device").symlink_to(device)

            inventory = manager.vkms_drm_inventory(drm)

        self.assertEqual([item["node"] for item in inventory], ["card1"])

    def test_virtual_kms_status_does_not_claim_hardware_when_module_is_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            modules = root / "modules"
            drm = root / "drm"
            modules.mkdir()
            drm.mkdir()

            report = manager.virtual_kms_status(modules, drm)

        self.assertFalse(report["module_loaded"])
        self.assertEqual(report["devices"], [])
        self.assertFalse(report["creates_nvidia_pci_device"])
        self.assertFalse(report["nvidia_prime_offload"])

    def test_simulation_uses_synthetic_pci_data_and_never_authorizes_installation(self):

        report = manager.simulated_secondary_gpu_layout_status()

        self.assertTrue(report["simulation"])
        self.assertFalse(report["hardware_present"])
        self.assertFalse(report["installation_allowed"])
        self.assertFalse(report["runtime_testable"])
        self.assertTrue(report["secondary_gpu_layout"]["eligible"])
        self.assertEqual(
            report["synthetic_nvidia_inventory"][0]["vendor_id"], "0x10de"
        )
        self.assertEqual(
            report["synthetic_nvidia_inventory"][0]["pci_address"], "0000:01:00.0"
        )

    def test_simulation_rejects_malformed_nvidia_device_ids(self):
        with self.assertRaises(ValueError):
            manager.simulated_secondary_gpu_layout_status(device_id="0xnot-a-device")

    def test_simulation_cli_never_calls_the_installer(self):
        output = io.StringIO()
        with redirect_stdout(output), patch.object(manager, "install_secondary_driver") as install:
            result = manager.main(["simulate"])

        install.assert_not_called()
        payload = json.loads(output.getvalue())
        self.assertEqual(result, 0)
        self.assertTrue(payload["simulation"])
        self.assertFalse(payload["installation_allowed"])
        self.assertFalse(payload["runtime_testable"])

    def test_incomplete_or_unreadable_pci_entries_are_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            pci_root = Path(tmp) / "pci"
            pci_root.mkdir()
            broken = pci_root / "0000:05:00.0"
            broken.mkdir()
            (broken / "vendor").write_text("0x10de", encoding="ascii")
            self.assertEqual(manager.detect_nvidia_devices(pci_root), [])

    def test_identifies_intel_primary_and_nvidia_secondary_layout(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pci = root / "pci"
            pci.mkdir()
            self.make_device(pci, "0000:00:02.0", "0x8086", "0x46a6", "0x030000", "i915", 1)
            self.make_device(pci, "0000:01:00.0", "0x10de", "0x2684", "0x030200", "nouveau", 0)
            report = manager.secondary_gpu_layout_status(pci, root / "drm")
            self.assertTrue(report["eligible"], report["blockers"])
            self.assertEqual(report["primary"]["pci_address"], "0000:00:02.0")
            self.assertEqual(report["nvidia_devices"][0]["pci_address"], "0000:01:00.0")

    def test_rejects_nvidia_device_marked_as_boot_display(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pci = root / "pci"
            pci.mkdir()
            self.make_device(pci, "0000:00:02.0", "0x8086", "0x46a6", "0x030000", "i915", 0)
            self.make_device(pci, "0000:01:00.0", "0x10de", "0x2684", "0x030000", "nvidia", 1)
            report = manager.secondary_gpu_layout_status(pci, root / "drm")
            self.assertFalse(report["eligible"])
            self.assertTrue(any("primary" in item.lower() for item in report["blockers"]))

    def test_rejects_unknown_primary_display_owner(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pci = root / "pci"
            pci.mkdir()
            self.make_device(pci, "0000:00:02.0", "0x8086", "0x46a6", "0x030000", "i915")
            self.make_device(pci, "0000:01:00.0", "0x10de", "0x2684", "0x030200", "nouveau", 0)
            report = manager.secondary_gpu_layout_status(pci, root / "drm")
            self.assertFalse(report["eligible"])
            self.assertTrue(report["blockers"])

    def test_rejects_nvidia_gpu_with_a_connected_display_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pci = root / "pci"
            pci.mkdir()
            self.make_device(pci, "0000:00:02.0", "0x8086", "0x46a6", "0x030000", "i915", 1)
            nvidia = self.make_device(pci, "0000:01:00.0", "0x10de", "0x2684", "0x030000", "nouveau", 0)
            drm = root / "drm"
            (drm / "card1-HDMI-A-1").mkdir(parents=True)
            (drm / "card1").mkdir()
            (drm / "card1" / "device").symlink_to(nvidia)
            (drm / "card1-HDMI-A-1" / "status").write_text("connected\n", encoding="ascii")
            report = manager.secondary_gpu_layout_status(pci, drm)
            self.assertFalse(report["eligible"])
            self.assertTrue(any("connected" in item.lower() for item in report["blockers"]))


    def test_prime_mode_allows_nvidia_connected_outputs_but_keeps_intel_primary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pci = root / "pci"
            pci.mkdir()
            self.make_device(pci, "0000:00:02.0", "0x8086", "0x46a6", "0x030000", "i915", 1)
            nvidia = self.make_device(pci, "0000:01:00.0", "0x10de", "0x2684", "0x030000", "nouveau", 0)
            drm = root / "drm"
            (drm / "card1-HDMI-A-1").mkdir(parents=True)
            (drm / "card1").mkdir()
            (drm / "card1" / "device").symlink_to(nvidia)
            (drm / "card1-HDMI-A-1" / "status").write_text("connected\n", encoding="ascii")
            report = manager.secondary_gpu_layout_status(pci, drm, allow_nvidia_connected_output=True)
            self.assertTrue(report["eligible"], report["blockers"])
            self.assertEqual(report["primary"]["vendor_id"], "0x8086")
            self.assertEqual(report["connected_nvidia_outputs"], ["0000:01:00.0 (card1-HDMI-A-1)"])

    def test_prime_install_environment_loads_native_drm_modeset_without_stock_bridge(self):
        env = manager.secondary_install_environment("prime")
        self.assertEqual(env["AUTOLOAD"], "1")
        self.assertEqual(env["LOAD_DESKTOP_KMS"], "1")
        self.assertEqual(env["STANDALONE_DESKTOP"], "1")
        self.assertEqual(env["BUILD_BRIDGES"], "0")

    def test_compute_install_environment_keeps_drm_modeset_disabled(self):
        env = manager.secondary_install_environment("compute")
        self.assertEqual(env["LOAD_DESKTOP_KMS"], "0")
        self.assertEqual(env["STANDALONE_DESKTOP"], "0")

    def _make_prime_userspace_tree(self, root, version="580.196.07", cuda_version=None, with_layer=True):
        libs = root / "libs"
        libs.mkdir()
        cuda_version = cuda_version or version
        for soname in (
            f"libcuda.so.{cuda_version}",
            f"libGLX_nvidia.so.{version}",
            f"libEGL_nvidia.so.{version}",
        ):
            (libs / soname).write_text("", encoding="ascii")
        (libs / "libcuda.so.1").symlink_to(f"libcuda.so.{cuda_version}")
        (libs / "libGLX_nvidia.so.0").symlink_to(f"libGLX_nvidia.so.{version}")
        (libs / "libEGL_nvidia.so.0").symlink_to(f"libEGL_nvidia.so.{version}")
        vulkan = root / "vulkan"
        vulkan.mkdir()
        (vulkan / "nvidia_icd.json").write_text(
            '{"file_format_version":"1.0.0","ICD":{"library_path":"libGLX_nvidia.so.0","api_version":"1.3.280"}}',
            encoding="utf-8",
        )
        layers = root / "layers"
        layers.mkdir()
        if with_layer:
            (layers / "nvidia_layers.json").write_text(
                '{"file_format_version":"1.2.0","layer":{"name":"VK_LAYER_NV_optimus","library_path":"libGLX_nvidia.so.0"}}',
                encoding="utf-8",
            )
        return libs, vulkan, layers

    def test_prime_mode_requires_matching_cuda_glx_egl_and_vulkan_userspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            libs, vulkan, layers = self._make_prime_userspace_tree(Path(tmp))
            report = manager.nvidia_prime_userspace_status([libs], [vulkan], [layers])
            self.assertTrue(report["eligible"], report["blockers"])
            self.assertEqual(report["version"], "580.196.07")
            self.assertEqual(set(report["libraries"]), {"CUDA", "GLX", "EGL"})
            self.assertTrue(report["vulkan_optimus_layer"])

    def test_prime_mode_rejects_mismatched_or_unsupported_550_userspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            libs, vulkan, layers = self._make_prime_userspace_tree(Path(tmp), version="550.163.01")
            report = manager.nvidia_prime_userspace_status([libs], [vulkan], [layers])
            self.assertFalse(report["eligible"])
            self.assertTrue(any("580" in item for item in report["blockers"]))

    def test_prime_mode_rejects_cuda_glx_version_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            libs, vulkan, layers = self._make_prime_userspace_tree(
                Path(tmp), version="580.196.07", cuda_version="550.163.01"
            )
            report = manager.nvidia_prime_userspace_status([libs], [vulkan], [layers])
            self.assertFalse(report["eligible"])
            self.assertTrue(any("CUDA" in item or "libcuda" in item for item in report["blockers"]))

    def test_prime_mode_requires_nvidia_vulkan_optimus_layer(self):
        with tempfile.TemporaryDirectory() as tmp:
            libs, vulkan, layers = self._make_prime_userspace_tree(Path(tmp), with_layer=False)
            report = manager.nvidia_prime_userspace_status([libs], [vulkan], [layers])
            self.assertFalse(report["eligible"])
            self.assertTrue(any("OPTIMUS" in item.upper() for item in report["blockers"]))

    def test_prime_mode_rejects_invalid_vulkan_icd_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            libs, vulkan, layers = self._make_prime_userspace_tree(Path(tmp))
            (vulkan / "nvidia_icd.json").write_text("{not-json", encoding="utf-8")
            report = manager.nvidia_prime_userspace_status([libs], [vulkan], [layers])
            self.assertFalse(report["eligible"])
            self.assertTrue(any("ICD" in item for item in report["blockers"]))

    def test_prime_mode_rejects_kernel_without_drm_kms_support(self):
        report = manager.parse_kernel_drm_config(
            "CONFIG_DRM=y\n# CONFIG_DRM_KMS_HELPER is not set\n"
        )
        self.assertFalse(report["eligible"])
        self.assertIn("CONFIG_DRM_KMS_HELPER", report["disabled"])

    def test_prime_mode_accepts_kernel_with_drm_and_kms_helpers(self):
        report = manager.parse_kernel_drm_config(
            "CONFIG_DRM=y\nCONFIG_DRM_KMS_HELPER=m\n"
        )
        self.assertTrue(report["eligible"], report)

    def test_rejects_vfio_bound_nvidia_device(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pci = root / "pci"
            pci.mkdir()
            self.make_device(pci, "0000:00:02.0", "0x8086", "0x46a6", "0x030000", "i915", 1)
            self.make_device(pci, "0000:01:00.0", "0x10de", "0x2684", "0x030200", "vfio-pci", 0)
            report = manager.secondary_gpu_layout_status(pci, root / "drm")
            self.assertFalse(report["eligible"])
            self.assertTrue(any("vfio" in item.lower() for item in report["blockers"]))


    def test_allows_unknown_secondary_boot_vga_when_intel_primary_is_confirmed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pci = root / "pci"
            pci.mkdir()
            self.make_device(pci, "0000:00:02.0", "0x8086", "0x46a6", "0x030000", "i915", 1)
            self.make_device(pci, "0000:01:00.0", "0x10de", "0x2684", "0x030200", "nouveau")
            report = manager.secondary_gpu_layout_status(pci, root / "drm")
            self.assertTrue(report["eligible"], report["blockers"])

    def test_no_nvidia_device_is_never_an_eligible_secondary_gpu(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pci = root / "pci"
            pci.mkdir()
            self.make_device(pci, "0000:00:02.0", "0x8086", "0x46a6", "0x030000", "i915", 1)
            report = manager.secondary_gpu_layout_status(pci, root / "drm")
            self.assertFalse(report["eligible"])
            self.assertTrue(any("no nvidia" in item.lower() for item in report["blockers"]))

    def test_module_alias_validation_matches_device_id_and_actual_pci_class(self):
        vga_alias = "pci:v000010DEd00002684sv*sd*bc03sc00i00*"
        three_d_alias = "pci:v000010DEd00002684sv*sd*bc03sc02i00*"
        self.assertTrue(manager._module_alias_matches_device([vga_alias], "0x2684", "0x030000"))
        self.assertTrue(manager._module_alias_matches_device([three_d_alias], "0x2684", "0x030200"))
        self.assertFalse(manager._module_alias_matches_device([vga_alias], "0x1234", "0x030000"))
        self.assertFalse(manager._module_alias_matches_device([vga_alias], "0x2684", "0x030200"))


class NvidiaDisplayRoutingTests(unittest.TestCase):
    def test_parses_xrandr_provider_capabilities(self):
        providers = nvidia_display.parse_xrandr_providers(
            "Providers: number : 2\n"
            "Provider 0: id: 0x48 cap: 0xf crtcs: 3 outputs: 6 associated providers: 1 name:modesetting\n"
            "Provider 1: id: 0x257 cap: 0x2 crtcs: 4 outputs: 5 associated providers: 1 name:NVIDIA-G0\n"
        )
        self.assertEqual(len(providers), 2)
        self.assertTrue(providers[0]["source_output"])
        self.assertTrue(providers[1]["sink_output"])
        self.assertEqual(providers[1]["name"], "NVIDIA-G0")


    def test_drm_inventory_reports_nvidia_rs_card_connectors_not_stock_cards(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pci = root / "pci"
            drm = root / "drm"
            drivers = root / "drivers"
            pci.mkdir()
            drm.mkdir()
            rs_driver = drivers / "nvidia_rs"
            nouveau_driver = drivers / "nouveau"
            rs_driver.mkdir(parents=True)
            nouveau_driver.mkdir(parents=True)

            for bdf, driver in (
                ("0000:01:00.0", rs_driver),
                ("0000:02:00.0", nouveau_driver),
            ):
                device = pci / bdf
                device.mkdir()
                (device / "vendor").write_text("0x10de", encoding="ascii")
                (device / "device").write_text("0x2684", encoding="ascii")
                (device / "class").write_text("0x030000", encoding="ascii")
                (device / "driver").symlink_to(driver)

            card1 = drm / "card1"
            card1.mkdir()
            (card1 / "device").symlink_to(pci / "0000:01:00.0")
            card2 = drm / "card2"
            card2.mkdir()
            (card2 / "device").symlink_to(pci / "0000:02:00.0")
            connector = drm / "card1-HDMI-A-1"
            connector.mkdir()
            (connector / "status").write_text("connected\n", encoding="ascii")

            inventory = manager.nvidia_drm_inventory(pci, drm)
            self.assertEqual([item["node"] for item in inventory], ["card1"])
            self.assertEqual(inventory[0]["driver"], "nvidia_rs")
            self.assertEqual(inventory[0]["connectors"], [
                {"name": "card1-HDMI-A-1", "status": "connected"}
            ])
            all_nvidia_cards = manager.nvidia_drm_inventory(pci, drm, driver_filter=None)
            self.assertEqual(
                [(item["node"], item["driver"]) for item in all_nvidia_cards],
                [("card1", "nvidia_rs"), ("card2", "nouveau")],
            )

    def test_selects_nvidia_output_sink_and_modesetting_output_source(self):
        nvidia, source, error = nvidia_display.choose_reverse_prime_providers([
            {"name": "modesetting", "source_output": True, "sink_output": True},
            {"name": "NVIDIA-G0", "source_output": False, "sink_output": True},
        ])
        self.assertIsNone(error)
        self.assertEqual(nvidia, "NVIDIA-G0")
        self.assertEqual(source, "modesetting")

    def test_refuses_ambiguous_or_missing_randr_providers(self):
        nvidia, source, error = nvidia_display.choose_reverse_prime_providers([
            {"name": "modesetting", "source_output": True},
            {"name": "NVIDIA-G0", "sink_output": True},
            {"name": "NVIDIA-G1", "sink_output": True},
        ])
        self.assertIsNone(nvidia)
        self.assertIsNone(source)
        self.assertIn("exactly one NVIDIA", error)

    def test_manager_installs_owned_helpers_for_prime_mode(self):
        manager_source = (ROOT / "flash_nvdriver_manager.py").read_text(encoding="utf-8")
        self.assertIn("flash-nvidia-offload", manager_source)
        self.assertIn("flash-nvidia-display", manager_source)
        self.assertIn("flash_nvidia_display.py", manager_source)


class NvdriverSourceContractTests(unittest.TestCase):
    def test_source_is_only_accepted_when_key_project_files_and_mit_license_exist(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)
            for name in ("Makefile", "Cargo.toml", "LICENSE"):
                (source / name).write_text(
                    "MIT License\nCopyright (c) 2026 QuixiAI / Eric Hartford\nPermission is hereby granted, free of charge, to any person obtaining a copy\n",
                    encoding="utf-8",
                )
            status = manager.source_status(source)
            self.assertTrue(status["ready"])
            self.assertTrue(status["mit_license"])
            (source / "LICENSE").write_text("missing license", encoding="utf-8")
            self.assertFalse(manager.source_status(source)["ready"])

    def test_source_pin_is_the_reviewed_upstream_commit(self):
        self.assertEqual(
            manager.PINNED_UPSTREAM_COMMIT,
            "8e6115c3e55b41fd3e98ca43b0080c30c4d20ca0",
        )

    def test_source_status_reports_an_uninitialized_submodule(self):
        with tempfile.TemporaryDirectory() as tmp:
            status = manager.source_status(Path(tmp) / "nvdriver")
            self.assertFalse(status["ready"])
            self.assertIn("Makefile", status["missing"])


class SafeStagingTests(unittest.TestCase):
    def test_stage_path_must_not_be_a_live_system_module_destination(self):
        for unsafe in (Path("/"), Path("/lib/modules"), Path("/usr/lib/modules"), Path("/usr/local/lib/modules")):
            with self.subTest(path=str(unsafe)):
                with self.assertRaises(ValueError):
                    manager.validate_stage_directory(unsafe)

    def test_stage_path_is_normalized_and_kept_outside_system_module_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "staged-modules"
            self.assertEqual(manager.validate_stage_directory(target), target.resolve())

    def test_secondary_install_environment_keeps_intel_as_primary(self):
        env = manager.secondary_install_environment("compute")
        self.assertEqual(env["AUTOLOAD"], "1")
        self.assertEqual(env["LOAD_DESKTOP_KMS"], "0")
        self.assertEqual(env["STANDALONE_DESKTOP"], "0")
        self.assertEqual(env["CONFIGURE_MODPROBE"], "1")
        self.assertEqual(env["CONFIGURE_UDEV"], "1")
        self.assertEqual(env["AUTO_TUNE"], "0")
        self.assertEqual(env["INSTALL_VOLTA_FOREVER"], "0")
        self.assertEqual(env["BUILD_BRIDGES"], "0")

    def test_install_is_explicitly_a_secondary_gpu_operation(self):
        parser = manager.build_argument_parser()
        choices = parser._subparsers._group_actions[0].choices
        self.assertEqual(set(choices), {"status", "init", "check", "build", "stage", "install", "simulate", "virtual-kms"})
        self.assertIn("--dry-run", choices["install"].format_help())
        self.assertNotIn("--simulate", choices["install"].format_help())
        self.assertIn("temporary", choices["simulate"].format_help().lower())
        self.assertIn("start", choices["virtual-kms"].format_help().lower())
        self.assertIn("status", choices["virtual-kms"].format_help().lower())
        self.assertIn("--source-dir", choices["install"].format_help())
        self.assertIn("--display-mode", choices["install"].format_help())
        self.assertEqual(choices["install"].get_default("display_mode"), "prime")

    def test_refuses_to_overwrite_unowned_prime_helper(self):
        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp) / "flash-nvidia-display"
            destination.write_text("user-owned file\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                manager.validate_owned_helper_destination(
                    destination, "FLASH_NVIDIA_DISPLAY_ROUTING_HELPER"
                )

    def test_accepts_existing_flash_owned_prime_helper(self):
        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp) / "flash-nvidia-display"
            destination.write_text(
                "# FLASH_NVIDIA_DISPLAY_ROUTING_HELPER\n",
                encoding="utf-8",
            )
            self.assertEqual(
                manager.validate_owned_helper_destination(
                    destination, "FLASH_NVIDIA_DISPLAY_ROUTING_HELPER"
                ),
                destination,
            )

    def test_refuses_symlink_at_prime_helper_destination(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "target"
            target.write_text("# FLASH_NVIDIA_DISPLAY_ROUTING_HELPER\n", encoding="utf-8")
            link = root / "flash-nvidia-display"
            link.symlink_to(target)
            with self.assertRaises(ValueError):
                manager.validate_owned_helper_destination(
                    link, "FLASH_NVIDIA_DISPLAY_ROUTING_HELPER"
                )


class KaliInstallerScriptTests(unittest.TestCase):
    def test_shell_variables_are_expanded_not_escaped_as_literals(self):
        installer = (ROOT / "install-flash-nvdriver-kali.sh").read_text(encoding="utf-8")
        self.assertNotIn("\\${", installer)
        self.assertIn('"${PACKAGES[@]}"', installer)
        self.assertIn('if [[ ${EUID:-$(id -u)} -ne 0 ]]; then', installer)
        self.assertIn('"${FLASH_NVD_REPO_DIR:-/opt/flash/linux-tools-nvdriver}"', installer)
        self.assertIn("NVIDIA_BOOT_PRIMARY=0", installer)
        self.assertIn('[[ "$NVIDIA_BOOT_PRIMARY" -eq 0 ]] || die', installer)


class KaliNvdriverUninstallerTests(unittest.TestCase):
    def test_uninstaller_has_correct_shell_expansions_and_owned_helper_cleanup(self):
        script = (ROOT / "uninstall-flash-nvdriver-kali.sh").read_text(encoding="utf-8")
        self.assertNotIn("\\${", script)
        self.assertIn('if [[ ${EUID:-$(id -u)} -ne 0 ]]; then', script)
        self.assertIn("UNLOAD=1 bash uninstall.sh", script)
        self.assertIn("FLASH_NVIDIA_PRIME_OFFLOAD_HELPER", script)
        self.assertIn("FLASH_NVIDIA_DISPLAY_ROUTING_HELPER", script)
        self.assertIn('update-initramfs -u -k "$KERNEL"', script)

    def test_prime_helper_sources_have_expected_ownership_markers(self):
        offload = (ROOT / "flash-nvidia-offload").read_text(encoding="utf-8")
        display = (ROOT / "flash_nvidia_display.py").read_text(encoding="utf-8")
        self.assertIn("FLASH_NVIDIA_PRIME_OFFLOAD_HELPER", offload)
        self.assertIn("FLASH_NVIDIA_DISPLAY_ROUTING_HELPER", display)


if __name__ == "__main__":
    unittest.main()
