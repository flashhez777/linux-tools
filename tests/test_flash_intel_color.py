#!/usr/bin/env python3
"""Contract tests for the FLASH Intel display color tuner."""
from pathlib import Path
import subprocess
import tempfile
import shlex
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash-intel-color.sh"


class IntelColorTunerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SCRIPT.read_text(encoding="utf-8") if SCRIPT.exists() else ""

    def test_script_exists_and_parses(self):
        self.assertTrue(SCRIPT.is_file())
        result = subprocess.run(["bash", "-n", str(SCRIPT)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_cli_exposes_rgb_tuning_controls(self):
        result = subprocess.run(["bash", str(SCRIPT), "help"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        for option in ("--brightness", "--contrast", "--gamma", "--red", "--green", "--blue", "--output"):
            self.assertIn(option, result.stdout)

    def test_graphics_component_downloads_bypass_stale_raw_cache(self):
        self.assertIn("Cache-Control: no-cache", self.source)
        self.assertIn("Pragma: no-cache", self.source)
        self.assertIn("flash_cache=headless-graphics-v1", self.source)
    def test_uses_linux_display_apis_and_intel_device_check(self):
        for value in ("XRRSetCrtcGamma", "drmModeCrtcSetGamma", "drmIsMaster",
                      "drmSetMaster", "0x8086", "/dev/dri/card"):
            self.assertIn(value, self.source)

    def test_persists_settings_and_x11_login_restore(self):
        for value in ("save_config", "settings.conf", "write_autostart",
                      "XDG_CONFIG_HOME", "XDG_SESSION_TYPE", "wayland"):
            self.assertIn(value, self.source)

    def test_automatic_color_setup_preserves_calibrated_icc_and_wayland_ownership(self):
        for value in (
            "initialize_default_color_tuning",
            "has_active_colord_display_profile",
            "device-get-default-profile",
            "identity gamma, neutral RGB/contrast",
            "Wayland compositor/colord owns display color output",
            "skipping direct gamma LUT writes",
        ):
            self.assertIn(value, self.source)

    def test_colord_icc_guard_runs_before_any_gamma_helper_write(self):
        apply = self.source.split("apply_current() {", 1)[1].split("apply_saved_output_colors()", 1)[0]
        self.assertLess(apply.index("has_active_colord_display_profile"), apply.index("ensure_helper"))

    def test_direct_color_writes_are_blocked_in_wayland_sessions(self):
        apply = self.source.split("apply_current() {", 1)[1].split("apply_saved_output_colors()", 1)[0]
        self.assertLess(apply.index('XDG_SESSION_TYPE:-'), apply.index("ensure_helper"))
        self.assertIn("Wayland color output is compositor/colord-managed", apply)

    def test_does_not_change_kernel_or_device_permissions(self):
        for forbidden in ("modprobe -r", "rmmod ", "chmod 666 /dev/dri",
                          "setfacl -m", "setcap "):
            self.assertNotIn(forbidden, self.source)

    def test_xlib_is_explicitly_checked_and_linked(self):
        for value in ("pkg-config --exists xrandr x11 libdrm",
                      "pkg-config --cflags xrandr x11 libdrm",
                      "pkg-config --libs xrandr x11 libdrm", "libx11-dev"):
            self.assertIn(value, self.source)

    def test_display_profiles_persist_safely_for_x11_login(self):
        for value in ("DISPLAY_CONFIG", "save-display)", "apply_saved_display",
                      "save_display_config", "XDG_SESSION_TYPE", "xrandr --output"):
            self.assertIn(value, self.source)
        self.assertIn("Do not delete lock files", self.source)
        self.assertNotIn('eval "$', self.source)

    def test_embedded_gamma_helper_compiles_and_guards_per_output_crtcs(self):
        marker = "<<'C_SOURCE'\n"
        self.assertIn(marker, self.source)
        c_source = self.source.split(marker, 1)[1].split("\nC_SOURCE", 1)[0]
        self.assertIn("target_output", c_source)
        self.assertIn("shares a CRTC with another connected output", c_source)
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "helper.c"
            binary = Path(tmp) / "helper"
            source.write_text(c_source, encoding="utf-8")
            cflags = subprocess.run(
                ["pkg-config", "--cflags", "xrandr", "x11", "libdrm"],
                capture_output=True, text=True, check=True,
            ).stdout
            libs = subprocess.run(
                ["pkg-config", "--libs", "xrandr", "x11", "libdrm"],
                capture_output=True, text=True, check=True,
            ).stdout
            result = subprocess.run(
                ["cc", "-O2", "-Wall", "-Wextra", "-Wpedantic",
                 *shlex.split(cflags), str(source), "-o", str(binary),
                 *shlex.split(libs), "-lm"],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_selected_display_color_profiles_are_saved_and_restored_separately(self):
        for value in ("TARGET_OUTPUT", "OUTPUT_CONFIG_DIR", "save_output_config",
                      "apply_saved_output_colors", "per-display color settings",
                      "shares a CRTC with another connected output",
                      "Per-output gamma control requires an active X11/XRandR session"):
            self.assertIn(value, self.source)

    def test_installer_is_headless_and_keeps_cli_graphics_dependencies(self):
        required = (
            "build-essential", "pkg-config", "libx11-dev", "libxrandr-dev", "libdrm-dev",
            "python3", "x11-xserver-utils", "x11-utils", "xcvt", "ddcutil", "i2c-tools",
            "colord", "xiccd", "mpv", "vainfo", "mesa-va-drivers", "mesa-vulkan-drivers",
            "vulkan-tools", "mesa-utils", "mangohud", "pciutils", "lshw", "acpi",
            "lm-sensors", "dmidecode", "usbutils", "util-linux", "procps", "kmod", "pkexec",
            "firmware-intel-graphics",
        )
        for package in required:
            self.assertIn(package, self.source)
        for removed_gui_dependency in ("python3-tk", "xfconf", "xfce4-settings", "xdg-user-dirs"):
            self.assertNotIn(removed_gui_dependency, self.source)
        self.assertNotIn("policykit-1", self.source)
        self.assertIn("required_packages", self.source)
        self.assertIn('command -v modinfo >/dev/null 2>&1', self.source)
        self.assertIn("apt-cache policy gamescope", self.source)
        self.assertIn("install_optional_gamescope", self.source)
        self.assertIn("dpkg-query -W", self.source)
        self.assertIn("install_headless_components", self.source)
        self.assertNotIn("install_ui", self.source)
        self.assertNotIn("run_gui", self.source)
        self.assertIn("All FLASH required and feature dependencies are already installed.", self.source)

    def test_waits_for_package_manager_without_deleting_locks(self):
        self.assertIn("wait_for_package_manager", self.source)
        self.assertIn("Do not delete lock files", self.source)
        self.assertNotIn("rm -f /var/lib/dpkg/lock", self.source)

    def test_gpu_inventory_backend_is_installed_without_a_gui_and_removed(self):
        for value in (
            'GPU_CONTROL_BACKEND_FILE="$DATA_DIR/flash_gpu_control_backend.py"',
            'GPU_CONTROL_BACKEND_REPO_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash_gpu_control_backend.py"',
            'gpu_control_tmp="$(mktemp "$DATA_DIR/.gpu-control-backend.XXXXXX.py")"',
            'fetch_file "$GPU_CONTROL_BACKEND_REPO_URL" "$gpu_control_tmp"',
            'install -m 0644 "$gpu_control_tmp" "$GPU_CONTROL_BACKEND_FILE"',
            "flash_gpu_control_backend",
        ):
            self.assertIn(value, self.source)
        self.assertNotIn("UI_FILE", self.source)
        self.assertNotIn("install_ui", self.source)
        uninstall = self.source.split("    uninstall)", 1)[1]
        self.assertIn("$GPU_CONTROL_BACKEND_FILE", uninstall)

    def test_installs_and_removes_headless_kernel_and_color_backends(self):
        for value in (
            "FAN_BACKEND_FILE",
            "FAN_BACKEND_REPO_URL",
            "flash_fan_control_backend.py",
            "KERNEL_BACKEND_FILE",
            "KERNEL_BACKEND_REPO_URL",
            "flash_intel_kernel_backend.py",
            "AUTOTUNE_BACKEND_FILE",
            "AUTOTUNE_BACKEND_REPO_URL",
            "GPU_COLOR_BACKEND_FILE",
            "GPU_COLOR_BACKEND_REPO_URL",
            "flash_gpu_color_backend.py",
            "KMS_CTM_HELPER",
            "KMS_CTM_SOURCE_REPO_URL",
            "flash-intel-kms-ctm.c",
            "install_kms_ctm_helper",
            "remove_kms_ctm_helper",
            "FLASH-KMS-CTM-1",
            '$(pkg-config --cflags libdrm)',
            "flash_intel_autotune.py",
            'autotune_tmp="$(mktemp "$DATA_DIR/.autotune-backend.XXXXXX.py")"',
            'gpu_color_tmp="$(mktemp "$DATA_DIR/.gpu-color-backend.XXXXXX.py")"',
            'install -m 0644 "$autotune_tmp" "$AUTOTUNE_BACKEND_FILE"',
            "import flash_intel_kernel_backend, flash_intel_autotune, flash_intel_autotune_service",
            "flash_intel_ctm_restore, flash_intel_ddc, flash_intel_display_backend",
            "flash_intel_memory_backend, flash_intel_gaming_backend, flash_gpu_control_backend",
            "flash_gpu_color_backend, flash_fan_control_backend",
            '/usr/bin/python3 -m py_compile "$backend_tmp" "$autotune_tmp" "$service_tmp" "$gpu_control_tmp" "$gpu_color_tmp" "$pipeline_tmp" "$ddc_tmp" "$display_tmp" "$memory_tmp" "$gaming_tmp" "$fan_tmp" "$ctm_restore_tmp"',
            "COLOR_PIPELINE_FILE",
            "COLOR_PIPELINE_REPO_URL",
            "CTM_HELPER",
            "CTM_SOURCE_REPO_URL",
            "flash-intel-ctm.c",
            "DDC_MODULE_FILE",
            "DDC_MODULE_REPO_URL",
            '$(pkg-config --cflags xrandr x11)',

        ):
            self.assertIn(value, self.source)
        uninstall = self.source.split("    uninstall)", 1)[1]
        self.assertIn("$KERNEL_BACKEND_FILE", uninstall)
        self.assertIn("$AUTOTUNE_BACKEND_FILE", uninstall)
        self.assertIn("$GPU_COLOR_BACKEND_FILE", uninstall)
        self.assertIn("$KMS_CTM_HELPER", uninstall)
        self.assertIn("remove_kernel_restore_service", uninstall)
        self.assertIn("remove_kms_ctm_helper", uninstall)
        self.assertIn("$COLOR_PIPELINE_FILE", uninstall)
        self.assertIn("$CTM_HELPER", uninstall)
        self.assertIn("$DDC_MODULE_FILE", uninstall)
        self.assertIn("$MEMORY_BACKEND_FILE", uninstall)
        self.assertIn("$GAMING_BACKEND_FILE", uninstall)
        self.assertIn("$FAN_BACKEND_FILE", uninstall)


    def test_display_mode_profiles_are_saved_and_restored_per_xrandr_output(self):
        for value in ("DISPLAY_MODE_CONFIG_DIR", "display-modes", "apply_saved_display_profile",
                      "for profile in", '"$DISPLAY_MODE_CONFIG_DIR/$output.conf"',
                      "reset-display [--output NAME]", "former single-monitor display.conf"):
            self.assertIn(value.lower(), self.source.lower())
        self.assertIn('save_display_config "$display_output"', self.source)
        self.assertIn('rm -f -- "$DISPLAY_MODE_CONFIG_DIR"/*.conf', self.source)

    def test_xrandr_boot_restore_stages_mode_and_transform_as_separate_operations(self):
        profile = self.source.split("apply_saved_display_profile() {", 1)[1].split(
            "apply_saved_display() {", 1
        )[0]
        self.assertIn("mode_args=(xrandr --output", profile)
        self.assertIn("mode_dryrun=(xrandr --dryrun", profile)
        self.assertIn("scale_args=(xrandr --output", profile)
        self.assertIn("scale_dryrun=(xrandr --dryrun", profile)
        self.assertLess(profile.index('"${mode_args[@]}"'), profile.index('"${scale_args[@]}"'))
        self.assertNotIn('args+=(--rotate "$rotation" --scale "$scale")', profile)
        self.assertIn('if [[ "$scale" != "1x1" && "$scale" != "1.0x1.0" ]] '.rstrip(), profile)
    def test_saved_rotation_restore_reads_active_randr_header_not_supported_rotation_list(self):
        profile = self.source.split("apply_saved_display_profile() {", 1)[1].split(
            "restore_saved_display_layout() {", 1
        )[0]
        self.assertIn("xrandr --verbose --query", profile)
        self.assertIn("0x[[:xdigit:]]+", profile)
        self.assertIn("$(i + 1)", profile)
        self.assertIn('"$current_rotation" == "$rotation"', profile)
        self.assertNotIn("Rotation:", profile)
    def test_multi_display_layout_is_validated_and_restored_after_mode_profiles(self):
        restore = self.source.split("restore_saved_display_layout() {", 1)[1].split(
            "apply_saved_display() {", 1
        )[0]
        for token in ("display-layout.json", "os.lstat", "st_uid", "0o077",
                      "outputs", "primary_count", "xrandr --dryrun",
                      "--pos", "--primary"):
            self.assertIn(token.lower(), restore.lower())
        apply = self.source.split("apply_saved_display() {", 1)[1].split("connector_property_slug() {", 1)[0]
        self.assertLess(apply.index("apply_saved_display_profile"), apply.index("restore_saved_display_layout"))
        self.assertLess(apply.index("restore_saved_display_layout"), apply.index("apply_saved_connector_properties"))
        cli_apply = self.source.split("    apply)", 1)[1].split("    preview)", 1)[0]
        self.assertLess(cli_apply.index("apply_saved_display"), cli_apply.index("apply_current"))
    def test_custom_mode_profile_cli_accepts_and_restores_modeline_fields(self):
        for value in ("--custom-name", "--custom-clock", "--custom-timings",
                      "--custom-flags", "CUSTOM_NAME=", "CUSTOM_CLOCK=",
                      "CUSTOM_TIMINGS=", "CUSTOM_FLAGS=",
                      "prepare_saved_custom_mode", "xrandr --dryrun"):
            self.assertIn(value.lower(), self.source.lower())
        self.assertIn('display_custom_name', self.source)
        self.assertIn('"$display_custom_flags"', self.source)

    def test_ctm_restore_module_is_installed_and_runs_at_x11_login(self):
        for value in (
            "CTM_RESTORE_FILE",
            "CTM_RESTORE_REPO_URL",
            "flash_intel_ctm_restore.py",
            "ctm_restore_tmp",
            "ctm-state.json",
            "--state-file",
        ):
            self.assertIn(value, self.source)
        self.assertIn('install -m 0644 "$ctm_restore_tmp" "$CTM_RESTORE_FILE"', self.source)
        self.assertIn('python3 "$CTM_RESTORE_FILE"', self.source)
        self.assertIn('"$CTM_HELPER"', self.source)
        self.assertIn("XDG_SESSION_TYPE", self.source)

    def test_preview_command_is_non_persistent_and_scoped_to_one_output(self):
        self.assertIn("preview)", self.source)
        preview = self.source.split("    preview)", 1)[1].split("    set)", 1)[0]
        self.assertIn("load_config", preview)
        self.assertIn("apply_current", preview)
        self.assertIn("TARGET_OUTPUT", preview)
        self.assertNotIn("save_config", preview)
        self.assertNotIn("save_output_config", preview)


    def test_apply_restores_modes_before_gamma_luts_and_output_color_profiles(self):
        apply = self.source.split("    apply)", 1)[1].split("    preview)", 1)[0]
        self.assertLess(apply.index("apply_saved_display"), apply.index("apply_current"))
        self.assertLess(apply.index("apply_current"), apply.index("apply_saved_output_colors"))

    def test_root_boot_service_persistently_runs_headless_auto_tune(self):
        for token in (
            "install_autotune_service", "flash-intel-autotune@",
            "flash-intel-autotune-service.py run --user %i", "systemctl enable",
            "systemctl restart", "systemctl start", "journalctl",
            "/etc/systemd/system/flash-intel-autotune@.service",
            "ReadWritePaths=/sys/class/drm /sys/devices /sys/class/backlight",
            "restore-user-profiles",
        ):
            self.assertIn(token.lower(), self.source.lower())
        unit = (ROOT / "systemd/flash-intel-autotune@.service").read_text(encoding="utf-8")
        for token in ("Type=simple", "Restart=on-failure", "ProtectHome=read-only",
                      "ProtectKernelTunables=no", "WantedBy=multi-user.target"):
            self.assertIn(token, unit)

    def test_restore_unit_enablement_is_not_failed_by_immediate_profile_restore(self):
        self.assertNotIn("systemctl enable --now", self.source)
        self.assertIn('run_privileged_command /usr/bin/systemctl enable "$instance"', self.source)
        self.assertIn('run_privileged_command /usr/bin/systemctl start "$instance"', self.source)
        self.assertIn("first boot restore did not complete", self.source)

    def test_login_restore_keeps_a_log_and_runs_ctm_after_mode_and_gamma_restore(self):
        wrapper = self.source.split('cat > "$AUTOSTART_WRAPPER" <<EOF', 1)[1].split("\\nEOF", 1)[0]
        self.assertIn("restore-last.log", wrapper)
        self.assertLess(wrapper.index("apply --backend auto --quiet"), wrapper.index("flash_intel_ctm_restore.py") if "flash_intel_ctm_restore.py" in wrapper else wrapper.index("--state-file"))
        self.assertIn("CTM restore failed", wrapper)
    def test_graphical_login_restore_waits_for_xrandr_session_and_retries_with_a_bound(self):
        wrapper = self.source.split('cat > "$AUTOSTART_WRAPPER" <<EOF', 1)[1].split("\nEOF", 1)[0]
        self.assertIn("xrandr --query", wrapper)
        self.assertIn("apply --backend auto --quiet", wrapper)
        self.assertIn("attempt", wrapper)
        self.assertIn("30", wrapper)
        self.assertIn("XDG_SESSION_TYPE", wrapper)
        self.assertIn("write_autostart", self.source)

    def test_optional_evdi_dkms_install_is_kernel_header_aware_and_does_not_autoload(self):
        for token in ("install_optional_evdi", "evdi-dkms", "dkms",
                      'linux-headers-$(uname -r)', "modinfo -n evdi",
                      "install-evdi)", "pkexec /usr/bin/apt-get",
                      "will not be loaded or made persistent until enabled"):
            self.assertIn(token.lower(), self.source.lower())

    def test_x11_login_restore_waits_for_each_saved_output_before_applying_profiles(self):
        wrapper = self.source.split('cat > "$AUTOSTART_WRAPPER" <<EOF', 1)[1].split("\nEOF", 1)[0]
        for token in ("xrandr --query", "display-modes/*.conf", "connector-properties/*.conf", "OUTPUT=",
                      '"\\$attempt" -lt 30', "sleep 1", "apply --backend auto --quiet"):
            self.assertIn(token.lower(), wrapper.lower())

    def test_connector_property_profiles_are_saved_per_output_and_reapplied_after_mode_restore(self):
        for token in ("CONNECTOR_PROPERTY_CONFIG_DIR", "save_connector_property_config",
                      "apply_saved_connector_property_profile", "apply_saved_connector_properties",
                      "save-connector-property)", "reset-display", "xrandr --output",
                      "Broadcast RGB", "max bpc", "scaling mode", "Colorspace"):
            self.assertIn(token.lower(), self.source.lower())

    def test_connector_property_persistence_uses_a_fixed_allowlist_and_validates_saved_values(self):
        for token in ("connector_property_slug", "limited 16:235",
                      "full aspect", "connector-properties", "*.conf",
                      "unknown saved connector property", "invalid saved connector value"):
            self.assertIn(token.lower(), self.source.lower())



    def test_custom_modeline_profile_is_saved_and_recreated_on_x11_boot_apply(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "home"
            config_home = home / ".config"
            bin_dir = home / ".local" / "bin"
            fake_bin = root / "bin"
            bin_dir.mkdir(parents=True)
            fake_bin.mkdir()
            (bin_dir / "flash-intel-color-helper").write_text(
                "#!/bin/sh\nexit 0\n", encoding="utf-8"
            )
            (bin_dir / "flash-intel-color-helper").chmod(0o755)
            log = root / "xrandr.log"
            xrandr = fake_bin / "xrandr"
            xrandr.write_text(
                "#!/usr/bin/env bash\n"
                'printf "%s\\n" "$*" >> "$XRANDR_LOG"\n'
                'if [[ "$*" == *"--query"* ]]; then\n'
                '  if [[ "$*" == *"--verbose"* ]]; then\n'
                '    printf "%s\\n" "Screen 0: minimum 320 x 200, current 1920 x 1080, maximum 8192 x 8192" "DP-1 connected 1920x1080+0+0 (0x123) normal (normal left inverted right x axis y axis)" "   1920x1080 60.00*+"\n'
                '  else\n'
                '    printf "%s\\n" "Screen 0: minimum 320 x 200, current 1920 x 1080, maximum 8192 x 8192" "DP-1 connected 1920x1080+0+0" "   1920x1080 60.00*+"\n'
                '  fi\n'
                'fi\n'
                'exit 0\n',
                encoding="utf-8",
            )
            xrandr.chmod(0o755)
            env = {
                **__import__("os").environ,
                "HOME": str(home),
                "XDG_CONFIG_HOME": str(config_home),
                "XDG_DATA_HOME": str(home / ".local" / "share"),
                "XDG_STATE_HOME": str(home / ".local" / "state"),
                "XDG_SESSION_TYPE": "x11",
                "DISPLAY": ":99",
                "PATH": f"{fake_bin}:{bin_dir}:/usr/bin:/bin",
                "XRANDR_LOG": str(log),
            }
            script = str(SCRIPT)
            save = subprocess.run(
                ["bash", script, "save-display",
                 "--output", "DP-1", "--mode", "1920x1080", "--rate", "120.19",
                 "--rotation", "normal", "--scale", "1.0x1.0",
                 "--colorspace", "Default",
                 "--custom-name", "FLASH_1920x1080_120190mHz_deadbeef",
                 "--custom-clock", "275.00",
                 "--custom-timings", "1920,1968,2000,2080,1080,1083,1088,1100",
                 "--custom-flags", "+hsync,-vsync"],
                env=env, text=True, capture_output=True, check=False,
            )
            self.assertEqual(save.returncode, 0, save.stderr + save.stdout)
            profile = config_home / "flash-intel-color" / "display-modes" / "DP-1.conf"
            saved = profile.read_text(encoding="utf-8")
            self.assertIn("CUSTOM_NAME=FLASH_1920x1080_120190mHz_deadbeef", saved)
            self.assertIn("CUSTOM_CLOCK=275.00", saved)
            self.assertIn("CUSTOM_TIMINGS=1920,1968,2000,2080,1080,1083,1088,1100", saved)
            self.assertIn("CUSTOM_FLAGS=+hsync,-vsync", saved)

            apply = subprocess.run(
                ["bash", script, "apply", "--backend", "auto", "--quiet"],
                env=env, text=True, capture_output=True, check=False,
            )
            self.assertEqual(apply.returncode, 0, apply.stderr + apply.stdout)
            commands = log.read_text(encoding="utf-8")
            self.assertIn("--newmode FLASH_1920x1080_120190mHz_deadbeef", commands)
            self.assertIn("--addmode DP-1 FLASH_1920x1080_120190mHz_deadbeef", commands)
            self.assertIn("--mode FLASH_1920x1080_120190mHz_deadbeef", commands)
            self.assertIn("1920 1968 2000 2080 1080 1083 1088 1100 +hsync -vsync", commands)


if __name__ == "__main__":
    unittest.main()
