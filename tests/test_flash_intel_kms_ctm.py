#!/usr/bin/env python3
"""Contract tests for the root-authorized, DRM atomic CRTC CTM fallback."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "flash-intel-kms-ctm.c"
UI = ROOT / "flash-intel-control-center.py"
INSTALLER = ROOT / "flash-intel-color.sh"


class IntelKmsCtmTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SOURCE.read_text(encoding="utf-8") if SOURCE.exists() else ""
        cls.ui = UI.read_text(encoding="utf-8") if UI.exists() else ""
        cls.installer = INSTALLER.read_text(encoding="utf-8") if INSTALLER.exists() else ""

    def test_helper_is_a_real_atomic_drm_ctm_client(self):
        for token in (
            "DRM_MODE_OBJECT_CRTC", '"CTM"', "DRM_MODE_PROP_BLOB",
            "drmModeObjectGetProperties", "drmModeGetPropertyBlob",
            "drmModeCreatePropertyBlob", "drmModeAtomicAddProperty",
            "drmModeAtomicCommit", "DRM_MODE_ATOMIC_TEST_ONLY",
        ):
            self.assertIn(token, self.source)

    def test_helper_requires_root_and_respects_existing_drm_master(self):
        self.assertIn("geteuid() != 0", self.source)
        self.assertIn("drmIsMaster", self.source)
        self.assertIn("drmSetMaster", self.source)
        self.assertIn("drmDropMaster", self.source)
        self.assertIn("will not override display ownership", self.source.lower())
        self.assertNotIn("drmSetMaster(fd) == 0 ||", self.source)

    def test_helper_checks_connector_crtc_sharing_and_readback_rollback(self):
        for token in (
            "DRM_MODE_CONNECTED", "shares a CRTC", "read_matrix",
            "previous CTM could not be restored", "DRM_MODE_ATOMIC_TEST_ONLY",
            "CTM_MAX_ABS",
        ):
            self.assertIn(token, self.source)

    def test_helper_has_no_shell_or_arbitrary_path_interface(self):
        for token in ("system(", "popen(", "execvp(", "/bin/sh", "shell=True"):
            self.assertNotIn(token, self.source)
        self.assertIn('"/dev/dri/card%d"', self.source)
        self.assertIn("O_NOFOLLOW", self.source)
        self.assertIn("valid_connector_token", self.source)

    def test_ui_uses_a_fixed_root_helper_and_explains_compositor_ownership(self):
        for token in (
            "SYSTEM_KMS_CTM_HELPER", "_run_kms_ctm_helper",
            "probe_kms_ctm", "apply_kms_ctm",
            "pkexec", "compositor owns DRM master",
        ):
            self.assertIn(token.lower(), self.ui.lower())

    def test_install_and_uninstall_manage_root_ctm_after_disabling_restore_instances(self):
        install_block = self.installer.split("    install|repair)", 1)[1].split("    doctor)", 1)[0]
        ui_block = self.installer.split("    ui)", 1)[1].split("    save-connector-property)", 1)[0]
        uninstall = self.installer.split("    uninstall)", 1)[1].split("    *)", 1)[0]
        self.assertIn("install_kms_ctm_helper", install_block)
        # Normal GUI launch is deliberately side-effect-free; helper setup is
        # performed by the explicit install command, not on every app launch.
        self.assertNotIn("install_kms_ctm_helper", ui_block)
        self.assertNotIn("install_kernel_restore_service", ui_block)
        self.assertIn("remove_kernel_restore_service", uninstall)
        self.assertIn("remove_kms_ctm_helper", uninstall)
        self.assertLess(uninstall.index("remove_kernel_restore_service"), uninstall.index("remove_kms_ctm_helper"))

    def test_installer_builds_and_installs_only_the_fixed_root_helper(self):
        for token in (
            "KMS_CTM_SOURCE_REPO_URL", "flash-intel-kms-ctm.c",
            "KMS_CTM_HELPER", "install_kms_ctm_helper",
            "root", "0:0:755", "pkg-config --cflags libdrm",
        ):
            self.assertIn(token, self.installer)


if __name__ == "__main__":
    unittest.main()
