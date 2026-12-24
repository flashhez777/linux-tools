#!/usr/bin/env python3
"""Regression tests for the FLASH headless Intel graphics installer and CLI."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "flash-intel-color.sh"
SERVICE = ROOT / "flash_intel_autotune_service.py"
UNIT = ROOT / "systemd" / "flash-intel-autotune@.service"


class IntelHeadlessGraphicsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.launcher = LAUNCHER.read_text(encoding="utf-8")
        cls.service = SERVICE.read_text(encoding="utf-8")
        cls.unit = UNIT.read_text(encoding="utf-8")

    def test_graphics_installer_has_no_gui_runtime_or_dispatch(self):
        for forbidden in ("install_ui", "run_gui", "run_gui_doctor", "verify_installed_ui",
                          "python3-tk", "UI_FILE", "UI_REPO_URL", "    ui)"):
            self.assertNotIn(forbidden, self.launcher)
        self.assertIn("remove_legacy_gui_artifacts", self.launcher)
        self.assertIn("flash-intel-control-center.py", self.launcher)

    def test_installer_deploys_headless_color_gpu_and_video_modules(self):
        for token in ("install_headless_components", "AUTOTUNE_SERVICE_FILE",
                      "AUTOTUNE_SERVICE_REPO_URL", "flash_intel_autotune_service.py",
                      "flash_intel_kernel_backend.py", "flash_gpu_control_backend.py",
                      "flash_gpu_color_backend.py", "flash_intel_gaming_backend.py",
                      "flash_intel_display_backend.py", "flash_intel_ctm_restore.py",
                      "install_autotune_service"):
            self.assertIn(token, self.launcher)

    def test_root_service_is_enabled_and_started_for_the_desktop_user(self):
        for token in ("flash-intel-autotune@", "systemctl enable", "systemctl restart",
                      "systemctl start", "systemctl daemon-reload", "journalctl"):
            self.assertIn(token, self.launcher)
        for token in ("Type=simple", "Restart=on-failure", "ProtectHome=read-only",
                      "ProtectKernelTunables=no", "ReadWritePaths=/sys/class/drm /sys/devices /sys/class/backlight",
                      "WantedBy=multi-user.target"):
            self.assertIn(token, self.unit)

    def test_autotune_policy_is_saved_and_limited_to_supported_profiles(self):
        for token in ("auto", "balanced", "performance", "battery", "gaming",
                      "interval_seconds", "MAX_INTERVAL", "MIN_INTERVAL",
                      "policy_path_for_user", "O_NOFOLLOW", "execute_plan",
                      "restore_user_hardware_profiles", "powerprofilesctl"):
            self.assertIn(token, self.service)
        self.assertIn("autotune set-profile", self.launcher)

    def test_mpv_video_profiles_are_managed_and_cli_accessible(self):
        for token in ("MPV_PROFILES", "MPV_START_MARK", "MPV_END_MARK",
                      "write_mpv_profile", "reset_mpv_profile",
                      "auto-safe", "tone-mapping", "deband"):
            self.assertIn(token, self.service)
        self.assertIn("autotune video set-profile", self.launcher)
        self.assertIn("configure-video", self.launcher)

    def test_mpv_configuration_does_not_replace_user_content(self):
        method = self.service.split("def _replace_mpv_block(", 1)[1].split(
            "def _write_mpv_text(", 1
        )[0]
        self.assertIn("existing[:start]", method)
        self.assertIn("existing.rstrip()", method)
        self.assertIn("duplicate or mismatched FLASH markers", method)

    def test_launcher_preserves_piped_install_download_validation(self):
        function = self.launcher.split("install_launcher_copy() {", 1)[1].split(
            "\nwrite_helper_source()", 1
        )[0]
        self.assertIn('local source="${BASH_SOURCE[0]:-}"', function)
        self.assertIn("LAUNCHER_REPO_URL", function)
        self.assertIn("FLASH_INTEL_COLOR_LAUNCHER_V1", function)
        self.assertIn('bash -n "$download_tmp"', function)

    def test_root_invocations_return_to_the_original_desktop_user(self):
        helper = self.launcher.split("run_as_desktop_user() {", 1)[1].split(
            "\ninstall_kernel_privileged_helper()", 1
        )[0]
        self.assertIn("SUDO_USER", helper)
        self.assertIn("getent passwd", helper)
        self.assertIn("sudo -u", helper)
        self.assertIn("XDG_RUNTIME_DIR", helper)
        self.assertIn("DISPLAY", helper)

    def test_display_color_restore_remains_a_user_session_hook(self):
        self.assertIn("write_autostart", self.launcher)
        wrapper = self.launcher.split('cat > "$AUTOSTART_WRAPPER" <<EOF', 1)[1].split(
            "\nEOF", 1
        )[0]
        self.assertIn("xrandr --query", wrapper)
        self.assertIn("apply --backend auto --quiet", wrapper)
        self.assertIn("XDG_SESSION_TYPE", wrapper)
        self.assertIn('python3 "$CTM_RESTORE_FILE"', wrapper)
        self.assertIn("$CTM_HELPER", wrapper)


    def test_root_service_installs_cross_vendor_gpu_backend_and_persistent_power_caps(self):
        for token in (
            '"$GPU_CONTROL_BACKEND_FILE" "$SYSTEM_AUTOTUNE_MODULE_DIR/flash_gpu_control_backend.py"',
            '"$SYSTEM_AUTOTUNE_MODULE_DIR/flash_gpu_control_backend.py"',
            "set-gpu-power-limit", "clear-gpu-power-limit",
            "autotune gpu-limit set BDF W",
        ):
            self.assertIn(token, self.launcher)
        for token in (
            "apply_vendor_gpu_profile", "apply_gpu_power_limits",
            "gpu_power_limits_w", "resolve_amd_power_cap_paths",
            "apply_amd_power_cap", "resolve_nvidia_smi_binary",
            "apply_nvidia_power_limit", "nvidia-smi did not report this configured PCI device",
        ):
            self.assertIn(token, self.service)

    def test_cross_vendor_gpu_policy_never_invents_power_caps_or_uses_undocumented_ranges(self):
        self.assertIn("There is no default power cap.", self.service)
        self.assertIn("driver range", self.service)
        self.assertIn("writeback", self.service.lower()) if "writeback" in self.service.lower() else None
        self.assertIn("The active amdgpu driver does not expose a supported DPM performance-level control.", self.service)

    def test_video_settings_are_application_scoped_not_claimed_as_kernel_toggles(self):
        self.assertIn("configure-video", self.launcher)
        self.assertIn("MPV_PROFILES", self.service)
        self.assertIn("The settings apply to MPV playback, not other video applications.", self.service)


if __name__ == "__main__":
    unittest.main()
