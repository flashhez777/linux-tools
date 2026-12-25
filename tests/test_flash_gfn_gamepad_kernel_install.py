from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "install-flash-gfn-gamepad-kernel.sh"
RULE = ROOT / "udev/72-flash-gfn-gamepad.rules"
TEMPLATE = ROOT / "config/flash-gfn-gamepad-profiles.json"


class KernelGamepadInstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = INSTALLER.read_text(encoding="utf-8")
        cls.rule = RULE.read_text(encoding="utf-8")

    def test_installer_is_marked_and_fetches_kernel_sources_from_a_verified_ref(self):
        self.assertIn("# FLASH_GFN_GAMEPAD_KERNEL_INSTALLER_V1", self.source)
        self.assertIn("FLASH_GFN_GAMEPAD_REF:-main", self.source)
        self.assertIn("drivers/flash-gfn-gamepad/$file", self.source)
        self.assertIn("flash_gfn_gamepad.c", self.source)
        self.assertIn("flash_gfn_gamepad_map.h", self.source)

    def test_installer_prefers_local_checkout_sources_for_private_feature_branches(self):
        self.assertIn('SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"', self.source)
        self.assertIn('local_source="$SCRIPT_DIR/$relative_path"', self.source)
        self.assertIn('if [ -f "$local_source" ] && [ ! -L "$local_source" ]; then', self.source)
        self.assertIn('fetch_repo_file "drivers/flash-gfn-gamepad/$file"', self.source)
        self.assertIn('fetch_repo_file "flash_gfn_gamepad_profiles.py"', self.source)

    def test_installer_disables_legacy_userspace_bridge_before_loading_kernel_module(self):
        self.assertIn('LEGACY_BRIDGE_SERVICE="flash-geforce-now-controller-bridge.service"', self.source)
        self.assertIn('LEGACY_UHID_SERVICE="flash-geforce-now-controller.service"', self.source)
        self.assertIn('for legacy_service in "$LEGACY_BRIDGE_SERVICE" "$LEGACY_UHID_SERVICE"; do', self.source)
        self.assertIn('systemctl disable --now "$legacy_service"', self.source)
        self.assertIn("competing physical-input owners", self.source)
        self.assertLess(
            self.source.index('for legacy_service in "$LEGACY_BRIDGE_SERVICE" "$LEGACY_UHID_SERVICE"; do'),
            self.source.index('modprobe "$MODULE_NAME" ||'),
        )

    def test_installer_uses_dkms_and_matching_running_kernel_headers(self):
        self.assertIn("dkms add -m", self.source)
        self.assertIn("dkms build -m", self.source)
        self.assertIn("dkms install -m", self.source)
        self.assertIn('/lib/modules/$(uname -r)/build', self.source)
        self.assertIn('depmod -a "$(uname -r)"', self.source)

    def test_installer_repairs_missing_kernel_headers_even_when_dkms_is_present(self):
        self.assertIn('command -v dkms >/dev/null 2>&1 || MISSING_PACKAGES+=(dkms)', self.source)
        self.assertIn('MISSING_PACKAGES+=("linux-headers-$(uname -r)")', self.source)
        self.assertIn('apt-get install -y --no-install-recommends "${MISSING_PACKAGES[@]}"', self.source)

    def test_installer_does_not_disable_secure_boot_or_signing_policy(self):
        self.assertIn("Secure Boot rejected the unsigned external module", self.source)
        self.assertIn("FLASH will not disable Secure Boot", self.source)
        self.assertNotIn("mokutil --disable-validation", self.source)
        self.assertNotIn("mokutil --import", self.source)

    def test_installer_deploys_persistent_profile_manager_and_default_config(self):
        self.assertIn("flash_gfn_gamepad_profiles.py", self.source)
        self.assertIn("flash-gfn-gamepad-profiles.json", self.source)
        self.assertIn('PROFILE_CONFIG_FILE="$PROFILE_CONFIG_DIR/profiles.json"', self.source)
        self.assertIn('if [ ! -e "$PROFILE_CONFIG_FILE" ]; then', self.source)
        self.assertIn("Preserving existing per-controller keybind profiles", self.source)
        self.assertIn('--apply-all --config "$PROFILE_CONFIG_FILE"', self.source)

    def test_udev_applies_profiles_on_virtual_gamepad_add(self):
        self.assertIn("# FLASH_GFN_GAMEPAD_UDEV_V1", self.rule)
        self.assertIn('KERNEL=="input[0-9]*"', self.rule)
        self.assertIn("flash_gfn_gamepad_profiles.py --apply-device /sys%p", self.rule)
        self.assertIn('ATTR{name}=="FLASH Steam Input Compatible Xbox 360 Gamepad"', self.rule)

    def test_uninstaller_removes_module_and_manager_but_preserves_user_profiles(self):
        self.assertIn('dkms remove -m "$PACKAGE_NAME" -v "$PACKAGE_VERSION" --all', self.source)
        self.assertIn('rm -f -- "$PROFILE_MANAGER_FILE"', self.source)
        self.assertIn("Saved per-controller profiles remain at $PROFILE_CONFIG_FILE", self.source)
        self.assertNotIn('rm -f -- "$PROFILE_CONFIG_FILE"', self.source)
        self.assertNotIn('rm -rf -- "$PROFILE_CONFIG_DIR"', self.source)

    def test_profile_template_is_a_versioned_empty_store(self):
        self.assertTrue(TEMPLATE.is_file())
        self.assertIn('"version": 1', TEMPLATE.read_text(encoding="utf-8"))
        self.assertIn('"controllers": {}', TEMPLATE.read_text(encoding="utf-8"))


class KernelHIDManagerInstallIntegrationTests(unittest.TestCase):
    def test_installer_deploys_manager_unit_rules_and_pinned_source_ref(self):
        root = Path(__file__).resolve().parents[1]
        script = (root / "install-flash-gfn-gamepad-kernel.sh").read_text(encoding="utf-8")
        for marker in (
            "flash_hid_kernel_manager.py",
            "flash-hid-kernel-manager.service",
            "71-flash-hid-kernel.rules",
            "FLASH_GFN_RAW_BASE",
            "FLASH_GFN_GAMEPAD_REF",
            "systemctl enable --now",
            "--status",
        ):
            self.assertIn(marker, script)
    
    def test_uninstaller_preserves_manager_when_legacy_uhid_service_remains(self):
        root = Path(__file__).resolve().parents[1]
        script = (root / "install-flash-gfn-gamepad-kernel.sh").read_text(encoding="utf-8")
        self.assertIn("/etc/systemd/system/flash-geforce-now-controller.service", script)
        self.assertIn("preserve_manager", script)


if __name__ == "__main__":
    unittest.main()
