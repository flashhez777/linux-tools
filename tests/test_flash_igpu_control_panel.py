#!/usr/bin/env python3
"""Contract tests for the FLASH single-GPU laptop control-panel installer."""

from pathlib import Path
import ast
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "flash-intel-control-center.py"
LAUNCHER = ROOT / "flash-intel-color.sh"
INSTALLER = ROOT / "install-flash-igpu-control-panel.sh"


class FlashIGPUControlPanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ui = UI.read_text(encoding="utf-8") if UI.exists() else ""
        cls.launcher = LAUNCHER.read_text(encoding="utf-8") if LAUNCHER.exists() else ""
        cls.installer = INSTALLER.read_text(encoding="utf-8") if INSTALLER.exists() else ""

    def test_control_panel_has_explicit_iGPU_brand_and_vendor_disclaimer(self):
        self.assertIn('APP_NAME = "FLASH Intel Graphics Control Center"', self.ui)
        self.assertIn("INTEL GRAPHICS CONTROL CENTER", self.ui)
        self.assertIn("not NVIDIA software or an NVIDIA kernel driver", self.ui)
        self.assertIn("Intel", self.ui)
        self.assertIn("AMD", self.ui)

    def test_gpu_discovery_uses_shared_cross_vendor_pci_backend(self):
        tree = ast.parse(self.ui, filename=str(UI))
        cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "ControlCenter")
        method = next(node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == "detect_gpu")
        source = ast.get_source_segment(self.ui, method) or ""
        self.assertIn("gpu_control_backend.detect_gpu_devices", source)
        self.assertIn("vendor", source)
        self.assertNotIn('vendor") != "0x8086', source)

    def test_home_reports_single_adapter_without_claiming_universal_igpu_identity(self):
        tree = ast.parse(self.ui, filename=str(UI))
        cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "ControlCenter")
        method = next(node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == "build_home")
        source = ast.get_source_segment(self.ui, method) or ""
        self.assertIn("Only one PCI display adapter is visible", source)
        self.assertIn("not a hardware classification", source)

    def test_desktop_and_menu_have_nvidia_control_panel_shortcut(self):
        for token in (
            "NVIDIA Control Panel.desktop",
            "Name=NVIDIA Control Panel",
            "FLASH iGPU",
            "not NVIDIA software",
            '"$NVIDIA_DESKTOP_SHORTCUT"',
            '"$NVIDIA_MENU_SHORTCUT"',
        ):
            self.assertIn(token, self.launcher)
        self.assertIn("NVIDIA Control Panel.desktop", self.launcher[self.launcher.index("uninstall)") :])

    def test_universal_installer_validates_and_runs_existing_control_panel_installer(self):
        self.assertTrue(INSTALLER.is_file())
        self.assertIn("FLASH_IGPU_CONTROL_PANEL_INSTALLER_V1", self.installer)
        self.assertIn("flash-intel-color.sh", self.installer)
        self.assertIn("bash -n", self.installer)
        self.assertIn('bash "$TMP_DIR/flash-intel-color.sh" install', self.installer)
        result = subprocess.run(["bash", "-n", str(INSTALLER)], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_installer_reports_progress_before_dependency_inventory_and_apt_work(self):
        dependency_setup = self.launcher.split("install_dependencies() {", 1)[1].split(
            "\n}\n\nfetch_file", 1
        )[0]
        self.assertIn('info "Checking required FLASH packages and build tools..."', dependency_setup)
        self.assertIn('info "APT index refresh can take a while; package installation starts immediately after it."', dependency_setup)
        self.assertIn('info "Required package and command checks passed."', dependency_setup)

    def test_piped_install_uses_controlling_terminal_for_sudo_authorization(self):
        self.assertIn("has_interactive_terminal()", self.launcher)
        self.assertIn('[[ -r /dev/tty && -w /dev/tty ]]', self.launcher)
        self.assertIn("sudo -v", self.launcher)
        self.assertIn("sudo -n apt-get", self.launcher)
        for function_name in (
            "install_kernel_privileged_helper()",
            "install_kernel_restore_service()",
            "run_privileged_command()",
        ):
            function_body = self.launcher.split(function_name, 1)[1].split("\n}\n", 1)[0]
            self.assertIn("has_interactive_terminal", function_body)

    def test_vendor_specific_firmware_and_tools_are_hardware_gated(self):
        for token in (
            "install_optional_intel_graphics()",
            "install_optional_amd_firmware()",
            '"0x8086"',
            '"0x1002"',
            "firmware-intel-graphics",
            "firmware-amd-graphics",
        ):
            self.assertIn(token, self.launcher)
        required = self.launcher.split("local -a required_packages=(", 1)[1].split("\n  )", 1)[0]
        for package in ("firmware-intel-graphics", "intel-gpu-tools", "intel-media-va-driver", "i965-va-driver"):
            self.assertNotIn(package, required)

    def test_project_readme_documents_iGPU_mode_and_shortcut(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("FLASH NVIDIA Control Panel (iGPU Edition)", readme)
        self.assertIn("NVIDIA Control Panel", readme)
        self.assertIn("Intel and AMD integrated graphics", readme)
        self.assertIn("install-flash-igpu-control-panel.sh", readme)


if __name__ == "__main__":
    unittest.main()
