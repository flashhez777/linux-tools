#!/usr/bin/env python3
"""Contract tests for the FLASH IGCC-inspired desktop control center."""
from pathlib import Path
import ast
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "flash-intel-control-center.py"
LAUNCHER = ROOT / "flash-intel-color.sh"


class IntelControlCenterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ui = UI.read_text(encoding="utf-8") if UI.exists() else ""
        cls.launcher = LAUNCHER.read_text(encoding="utf-8") if LAUNCHER.exists() else ""

    def test_ui_exists_and_is_valid_python(self):
        self.assertTrue(UI.is_file())
        ast.parse(self.ui, filename=str(UI))
        pipeline = ROOT / "flash_intel_color_pipeline.py"
        self.assertTrue(pipeline.is_file())

    def test_shell_launcher_has_ui_command_and_download_validation(self):
        self.assertIn("ui)", self.launcher)
        self.assertIn("install_ui", self.launcher)
        self.assertIn("flash-intel-control-center.py", self.launcher)
        self.assertIn("resolve_tk_python", self.launcher)
        self.assertIn("flash_intel_kernel_backend.py", self.launcher)
        self.assertIn("flash_intel_autotune.py", self.launcher)
        self.assertIn("flash_gpu_color_backend.py", self.launcher)
        self.assertIn("flash-intel-kms-ctm.c", self.launcher)
        self.assertIn("install_kms_ctm_helper", self.launcher)
        self.assertIn('"$python_bin" -m py_compile "$tmp" "$backend_tmp" "$autotune_tmp" "$gpu_control_tmp" "$gpu_color_tmp" "$pipeline_tmp" "$ddc_tmp" "$display_tmp" "$memory_tmp" "$gaming_tmp" "$fan_tmp" "$ctm_restore_tmp"', self.launcher)
        self.assertIn("COLOR_PIPELINE_REPO_URL", self.launcher)
        self.assertIn("CTM_SOURCE_REPO_URL", self.launcher)
        self.assertIn('cc -O2 -Wall -Wextra -Wpedantic', self.launcher)
        self.assertIn("flash-intel-color-ctm-helper", self.launcher)
        self.assertIn("KERNEL_BACKEND_REPO_URL", self.launcher)
        self.assertIn("$KERNEL_BACKEND_FILE", self.launcher)
        self.assertIn("install_kernel_privileged_helper", self.launcher)
        self.assertIn("authorize_sudo", self.launcher)
        self.assertIn("sudo -n install -D -o root -g root -m 0755", self.launcher)
        self.assertIn("SYSTEM_KERNEL_HELPER", self.launcher)

    def test_installer_creates_desktop_and_app_menu_shortcuts(self):
        for token in ("write_desktop_shortcuts", "xdg-user-dir", "Desktop",
                      "flash-intel-control-center.desktop", "applications",
                      "Categories=Settings;HardwareSettings;", "chmod 0755"):
            self.assertIn(token, self.launcher)

    def test_shortcut_points_to_installed_ui_launcher_and_is_removed_on_uninstall(self):
        self.assertIn('Exec="$desktop_exec" ui', self.launcher)
        self.assertIn('desktop_exec="${INSTALLED_SCRIPT', self.launcher)
        self.assertIn('rm -f -- "$desktop_dir/FLASH Graphics Control Center.desktop" "$MENU_SHORTCUT"', self.launcher)

    def test_tkinter_and_xrandr_dependencies_are_installed(self):
        self.assertIn("python3-tk", self.launcher)
        self.assertIn("x11-xserver-utils", self.launcher)

    def test_igcc_navigation_and_tabs_exist(self):
        for label in ("Home", "Display", "Video", "Performance", "System", "Support", "Preferences",
                      "General", "Color", "Information", "Global Settings"):
            self.assertIn(label, self.ui)

    def test_color_and_ycbcr_controls_are_hardware_aware(self):
        for token in ("Brightness", "Contrast", "Gamma", "Hue", "Saturation",
                      "Red", "Green", "Blue", "Colorspace", "BT709_YCC",
                      "probe_ctm", "compose_color_matrix", "reset_ctm",
                      "CTM property", "ADOPT CURRENT TRANSFORM"):
            self.assertIn(token, self.ui)

    def test_video_controls_save_an_optional_mpv_profile(self):
        for token in ("Sharpness", "Intel skin-tone enhancement", "deinterlace", "deband", "hqdn3d", "flash-igcc-video", "mpv.conf"):
            self.assertIn(token, self.ui)

    def test_gui_does_not_claim_unavailable_driver_features(self):
        for token in ("not exposed", "compositor", "hardware-dependent", "disabled"):
            self.assertIn(token, self.ui.lower())

    def test_ui_calls_cli_without_shell_interpolation(self):
        self.assertIn("subprocess.run", self.ui)
        self.assertIn("shell=False", self.ui)

    def test_long_pages_have_a_scrollable_workspace(self):
        for token in ("content_canvas", "ttk.Scrollbar", "yview_scroll"):
            self.assertIn(token, self.ui)

    def test_display_mode_changes_are_persisted_and_wayland_is_guarded(self):
        for token in ("persist_display_profile", "save-display", "is_wayland_session",
                      "Physical display-mode changes must be made through your Wayland compositor"):
            self.assertIn(token, self.ui)


    def test_custom_display_resolution_has_cvt_mode_generation_and_timed_rollback(self):
        for token in ("CUSTOM RESOLUTION", "TEST CUSTOM RESOLUTION",
                      "create_custom_display_mode", "cvt", "--newmode", "--addmode",
                      "validate_custom_mode_request", "generate_automatic_cvt_modeline",
                      "Automatic timing", "confirm_display_mode", "custom_mode"):
            self.assertIn(token.lower(), self.ui.lower())

    def test_display_scaling_exposes_xrandr_presets_and_driver_advertised_scaling(self):
        for token in ("0.5x0.5", "0.67x0.67", "0.75x0.75", "1.25x1.25",
                      "1.5x1.5", "2.0x2.0", "Scaling mode",
                      "randr_property_info(output_name",
                      "GPU scaling is unavailable", "active driver did not advertise a writable"):
            self.assertIn(token.lower(), self.ui.lower())

    def test_display_mode_changes_use_staged_xrandr_transaction_and_rollback(self):
        backend = (ROOT / "flash_intel_display_backend.py").read_text(encoding="utf-8")
        for token in (
            "run_display_mode_transaction", "run_xrandr_mode_transaction",
            "requested_rotation", "rollback_succeeded", "old_transform",
        ):
            self.assertIn(token.lower(), self.ui.lower())
        for token in (
            "build_xrandr_scale_command", "preflight-scale", "apply-scale",
            "configure crtc", "mode_applied", "mode_attempted",
        ):
            self.assertIn(token.lower(), backend.lower())

    def test_display_page_exposes_multi_monitor_layout_and_primary_output_controls(self):
        for token in (
            "MULTI-DISPLAY LAYOUT",
            "APPLY RELATIVE POSITION",
            "SET PRIMARY DISPLAY",
            "apply_output_layout",
            "set_primary_output",
            "parse_xrandr_layout",
            "run_xrandr_position_transaction",
            "left-of",
            "right-of",
            "above",
            "below",
        ):
            self.assertIn(token.lower(), self.ui.lower())

    def test_multi_display_layout_profile_is_private_and_saved_after_apply(self):
        for token in ("display_layout_file", "save_xrandr_layout_profile",
                      "display-layout.json", "tempfile.mkstemp",
                      "os.chmod(tmp_name, 0o600)", "os.replace(tmp_name") :
            self.assertIn(token.lower(), self.ui.lower())
    def test_nvidia_change_resolution_signal_controls_are_hardware_capability_checked(self):
        for token in ("Desktop color depth", "Output color depth",
                      "Output color format", "Output dynamic range",
                      "Broadcast RGB", "max bpc", "Colorspace",
                      "xdpyinfo", "APPLY MAX BPC", "APPLY RGB RANGE"):
            self.assertIn(token.lower(), self.ui.lower())

    def test_custom_resolution_is_persistent_per_output_and_recreated_on_x11_login(self):
        backend = (ROOT / "flash_intel_display_backend.py").read_text(encoding="utf-8")
        for token in ("--dryrun", "old_transform", "persist_display_profile",
                      "--custom-name", "--custom-clock", "--custom-timings",
                      "--custom-flags", "recreated on subsequent X11 logins",
                      "prepare_saved_custom_mode", "CUSTOM_NAME",
                      "CUSTOM_TIMINGS", "display-modes", "load_saved_custom_modeline",
                      "XDG_SESSION_TYPE"):
            self.assertIn(token.lower(), self.ui.lower() + self.launcher.lower())
        self.assertIn("build_xrandr_transform_args", self.ui)
        self.assertIn('"--transform"', backend)

    def test_automatic_monitor_mode_uses_edid_preference_and_advertised_refresh_rates(self):
        backend = (ROOT / "flash_intel_display_backend.py").read_text(encoding="utf-8")
        for token in ("AUTO SELECT NATIVE + MAX REFRESH",
                      "auto_select_monitor_mode", "select_optimal_mode",
                      "APPLY NEUTRAL / D65 BASELINE", "neutral display baseline"):
            self.assertIn(token.lower(), self.ui.lower())
        for token in ("edid-preferred", "xrandr-preferred", "largest-advertised",
                      "advertised_rates_hz"):
            self.assertIn(token.lower(), backend.lower())

    def test_custom_resolution_uses_automatic_timing_only(self):
        for token in ('custom_timing_var = tk.StringVar(value="Automatic")',
                      'values=("Automatic",)',
                      "generate_automatic_cvt_modeline"):
            self.assertIn(token.lower(), self.ui.lower())
        self.assertNotIn('values=("reduced", "standard")', self.ui.lower())

    def test_monitor_detection_uses_kernel_drm_connectors_and_edid_identity(self):
        for token in ("AUTO-DETECT MONITORS", "auto_detect_monitors",
                      "collect_connector_inventory", "connected monitors",
                      "preferred_timing", "checksum_valid"):
            self.assertIn(token.lower(), self.ui.lower())


    def test_i915_xe_and_panel_brightness_changes_are_saved_for_boot_restore(self):
        for token in (
            "hardware-settings.json", "load_hardware_restore_profile",
            "save_hardware_restore_profile", "persist_intel_frequency_profile",
            "persist_backlight_profile",
            "pci_address", "intel_frequencies", "backlights",
            "The value is saved for automatic restoration at boot.",
        ):
            self.assertIn(token.lower(), self.ui.lower())

    def test_preferences_explain_ordered_restore_and_wayland_ownership(self):
        for token in (
            "ENABLE ALL RESTORE", "root-owned boot service",
            "connector signals", "per-output gamma", "CTM hue/saturation",
            "i915/Xe frequency limits", "Wayland remain owned by the active compositor",
            "colord", "gaming-profiles.json", "mpv.conf",
        ):
            self.assertIn(token.lower(), self.ui.lower())

    def test_i915_gpu_frequency_controls_are_driver_gated_and_reversible(self):
        for token in ("_build_i915_frequency_control", "write-i915-frequency",
                      "AUTOMATIC", "PERFORMANCE", "REVERT LAST",
                      "apply_i915_frequency_limits"):
            self.assertIn(token.lower(), self.ui.lower())
        backend = (ROOT / "flash_intel_kernel_backend.py").read_text(encoding="utf-8")
        self.assertIn("def resolve_i915_card_path", backend)
        self.assertIn("def apply_i915_frequency_limits", backend)


    def test_monitor_edid_override_is_export_only_and_never_flashes_monitor_eeprom(self):
        for token in ("EXPORT CRU-STYLE EDID OVERRIDE", "add_edid_detailed_timing",
                      "asksaveasfilename", "does not write monitor EEPROM"):
            self.assertIn(token.lower(), self.ui.lower())

    def test_performance_page_uses_kernel_telemetry_and_guarded_controls(self):
        for token in ("build_performance", "collect_snapshot", "freq0",
                      "write-frequency", "write-backlight", "pkexec",
                      "intel_gpu_top", "thermal sensors",
                      "i915 frequency telemetry", "telemetry-only", "rc6 residency"):
            self.assertIn(token.lower(), self.ui.lower())
        self.assertIn('if self.page == "Display":', self.ui)
        self.assertIn('self.show_page("Performance")', self.ui)
        # DRM fdinfo parsing belongs to the standalone kernel backend.
        backend = (ROOT / "flash_intel_kernel_backend.py").read_text(encoding="utf-8")
        self.assertIn("drm-engine-", backend.lower())

    def test_performance_power_profiles_are_optional_and_capability_checked(self):
        for token in ("powerprofilesctl", "performance", "balanced", "power-saver",
                      "tlp.service", "auto-cpufreq.service", "tuned.service",
                      "laptop-mode.service", "set_power_profile"):
            self.assertIn(token.lower(), self.ui.lower())

    def test_video_page_exposes_mpV_processing_options_and_profiles(self):
        for token in ("video_profile_var", "apply_video_preset", "deinterlace_enabled",
                      "deband_enabled", "denoise_enabled", "hqdn3d",
                      "unsharp", "tone-mapping", "cscale", "EWA Lanczos Sharp",
                      "hwdec_enabled", "auto-safe", "interpolation_enabled",
                      "display-resample"):
            self.assertIn(token.lower(), self.ui.lower())

    def test_performance_page_has_optional_live_sampling_and_gpu_power(self):
        for token in ("performance_auto", "AUTO REFRESH (3.5s)", "LIVE ENGINE BUSY",
                      "_engine_busy_sample", "power telemetry"):
            self.assertIn(token.lower(), self.ui.lower())
        backend = (ROOT / "flash_intel_kernel_backend.py").read_text(encoding="utf-8")
        self.assertIn("def collect_power", backend)
        self.assertIn('"power": collect_power(hwmon_root)', backend)


    def test_connector_apply_verification_uses_shared_indentation_aware_parser(self):
        self.assertIn("return display_backend.parse_randr_properties(", self.ui)
        self.assertNotIn('re.match(r"^\\\\\\\\s*"', self.ui)

    def test_connector_signal_controls_are_detected_and_rollback_protected(self):
        for token in ("Broadcast RGB", "max bpc", "HDR_OUTPUT_METADATA",
                      "apply_randr_property_confirmed", "Reverting in", "APPLY RGB RANGE",
                      "APPLY MAX BPC", "dialog.protocol(\"WM_DELETE_WINDOW\", rollback)",
                      "self.randr_property_info(output, property_name)"):
            self.assertIn(token.lower(), self.ui.lower())

    def test_display_detect_refresh_uses_the_actual_navigation_page_name(self):
        self.assertIn('if self.page == "Display":', self.ui)

    def test_intel_auto_tune_page_has_hardware_aware_profiles_and_reversible_apply(self):
        for token in (
            "Auto-Tune", "build_auto_tune", "run_auto_tune", "restore_auto_tune",
            "AUTO-TUNE EVERYTHING", "RESTORE LAST AUTO-TUNE",
            "_collect_auto_tune_plan", "autotune_backend.build_plan",
            "autotune_backend.execute_plan", "autotune_backend.inverse_plan",
            "autotune_backend.write_undo_state", "autotune_backend.read_undo_state",
            "powerprofilesctl", "persist_intel_frequency_profile",
            "The previous values are saved",
        ):
            self.assertIn(token.lower(), self.ui.lower())
        backend = ROOT / "flash_intel_autotune.py"
        self.assertTrue(backend.is_file())
        source = backend.read_text(encoding="utf-8").lower()
        for token in (
            "detect_power_source", "power_manager_conflict",
            "write_undo_state", "execute_plan", "rollback",
            "rpn", "rpe", "rp0", "preserved",
        ):
            self.assertIn(token.lower(), source)
        self.assertIn("Auto-Tune", self.ui)

    def test_video_hardware_decode_and_motion_options_are_mpv_scoped(self):
        for token in ("hwdec_enabled", "auto-safe", "interpolation_enabled",
                      "display-resample", "Enable hardware decoding",
                      "Enable display-resample interpolation"):
            self.assertIn(token.lower(), self.ui.lower())

    def test_display_color_expansion_includes_edid_icc_temperature_and_connector_profiles(self):
        backend = (ROOT / "flash_intel_display_backend.py").read_text(encoding="utf-8")
        for token in ("flash_intel_display_backend", "Kernel connector and EDID",
                      "build_icc_color_management", "colormgr", "IMPORT ICC / ICM PROFILE",
                      "device-make-profile-default", "White-point temperature",
                      "build_white_balance_matrix", "Additional standard connector controls",
                      "per-display color settings", "--output"):
            self.assertIn(token.lower(), self.ui.lower() + self.launcher.lower())
        for token in ("scaling mode", "content type", "underscan", "privacy-screen sw-state"):
            self.assertIn(token.lower(), backend.lower())
        self.assertIn("collect_connector_inventory", self.ui)
        self.assertIn("safe_connector_controls", self.ui)
        self.assertIn("DISPLAY_BACKEND_FILE", self.launcher)

    def test_display_color_apply_requires_a_selected_output(self):
        body = self.ui.split("    def apply_color(", 1)[1].split("    def apply_colorspace(", 1)[0]
        self.assertIn("if not output:", body)
        self.assertIn("Select a connected display before applying a display-specific color profile.", body)
        self.assertIn('args.extend(["--output", str(output["name"])])', body)

    def test_monitor_selection_rebuilds_display_controls_and_profiles_remain_per_output(self):
        self.assertIn('output_box.bind("<<ComboboxSelected>>", lambda _e: self.show_page("Display"))', self.ui)
        self.assertIn('profile_args.extend(["--output", str(output["name"])])', self.ui)
        self.assertIn('profile_args = ["set", "--brightness"', self.ui)

    def test_intel_kernel_driver_panel_inspects_parameters_overrides_symbols_and_dwords_read_only(self):
        for token in (
            "build_intel_kernel_driver_controls",
            "collect_intel_driver_inventory",
            "EXPORT INTEL DRIVER REPORT",
            "kernel command line",
            "modprobe options",
            "DWord",
            "kernel function symbols",
            "kallsyms",
            "ctx_restore_post_bb",
            "write disabled",
            "debugfs",
            "raw MMIO or register writes",
            "read-only",
        ):
            self.assertIn(token.lower(), self.ui.lower())

    def test_vendor_gpu_control_page_exposes_only_driver_backed_controls(self):
        for token in ("GPU Control", "build_gpu_control", "gpu_control_backend.collect_snapshot",
                      "NVIDIA PowerMizer", "apply_nvidia_powermizer",
                      "NVIDIA board power limit", "write-nvidia-power-limit",
                      "AMD DPM performance level", "write-amd-performance-level",
                      "AMD board power cap", "write-amd-power-cap",
                      "Intel Xe GT frequency", "capability-gated",
                      "pci_hardware", "PCIe link", "Runtime PM", "IOMMU group",
                      "self._build_frequency_control(card, kernel_device, group)") :
            self.assertIn(token.lower(), self.ui.lower() + self.launcher.lower())
        kernel_backend_source = (ROOT / "flash_intel_kernel_backend.py").read_text(encoding="utf-8")
        self.assertIn("def apply_nvidia_power_limit", kernel_backend_source)
        self.assertIn("resolve_nvidia_smi_binary", kernel_backend_source)
        backend = (ROOT / "flash_gpu_control_backend.py").read_text(encoding="utf-8")
        for token in ("nvidia-smi", "nvidia-settings", "power.min_limit",
                      "GPUPowerMizerMode", "amdgpu", "power_dpm_force_performance_level"):
            self.assertIn(token.lower(), backend.lower())

    def test_graphics_page_exposes_safe_per_application_3d_profiles(self):
        backend = (ROOT / "flash_intel_gaming_backend.py").read_text(encoding="utf-8")
        for token in ("Graphics", "build_graphics", "gaming_backend.validate_profile",
                      "gaming_backend.build_launch_spec", "MangoHud",
                      "APPLICATION PROFILE", "LAUNCH PROFILE"):
            self.assertIn(token.lower(), self.ui.lower() + self.launcher.lower())
        for token in ("DRI_PRIME", "MESA_SHADER_CACHE_DISABLE", "MESA_SHADER_CACHE_MAX_SIZE",
                      "mesa_glthread", "MANGOHUD_CONFIG", "fps_limit", "gl_vsync",
                      "vsync", "frame_timing", "gpu_temp", "vram", "shell=False"):
            self.assertIn(token.lower(), backend.lower() + self.ui.lower())
        for token in ("Advanced Mesa and presentation controls", "MangoHud telemetry overlay fields",
                      "Vulkan presentation mode", "OpenGL VSync", "shader cache"):
            self.assertIn(token.lower(), self.ui.lower())
        self.assertIn("flash_intel_gaming_backend.py", self.launcher)

    def test_memory_page_reports_dedicated_segment_semantics_without_fake_vram_slider(self):
        backend = (ROOT / "flash_intel_memory_backend.py").read_text(encoding="utf-8")
        self.assertIn("DedicatedSegmentSize", backend)
        self.assertIn("does not allocate physical VRAM", backend)
        self.assertIn("Graphics Stolen Memory", backend)
        self.assertIn("build_memory_controls", self.ui)
        self.assertIn("flash_intel_memory_backend.py", self.launcher)
        self.assertNotIn("set_dedicated_segment_size", self.ui.lower())


    def test_graphics_profiles_expose_gamescope_and_native_game_upscaler_modes(self):
        backend = (ROOT / "flash_intel_gaming_backend.py").read_text(encoding="utf-8")
        for token in ("gamescope-fsr", "gamescope-nis", "native-dlss",
                      "native-fsr", "native-xess", "render_scale",
                      "upscaler_sharpness"):
            self.assertIn(token.lower(), backend.lower() + self.ui.lower())
        for token in ("Gamescope FSR 1", "Gamescope NIS",
                      "DLSS is enabled by supported games",
                      "XeSS is enabled by supported games",
                      "Gamescope FSR requires gamescope"):
            self.assertIn(token.lower(), self.ui.lower())


    def test_gamescope_profiles_expose_all_documented_scaler_modes(self):
        for token in ("gamescope_scaler", "Gamescope scaling mode",
                      "Integer (nearest integer multiples)", "Fit", "Fill", "Stretch"):
            self.assertIn(token.lower(), self.ui.lower())

    def test_system_page_offers_read_only_root_hardware_inventory_via_fixed_helper(self):
        for token in ("READ HARDWARE INVENTORY (ROOT)", "request_system_inventory",
                      '"inventory"', "SYSTEM_KERNEL_HELPER",
                      "pkexec", "lshw", "lspci", "lsblk", "dmidecode",
                      "shell=False"):
            self.assertIn(token.lower(), self.ui.lower() + self.launcher.lower())
        self.assertNotIn("pkexec, *command", self.ui)

    def test_kernel_backend_is_installed_and_not_a_privileged_root_gui(self):
        self.assertIn("flash_intel_kernel_backend", self.ui)
        self.assertIn("flash_intel_color_pipeline", self.ui)
        self.assertIn("flash_intel_ddc", self.ui)
        self.assertIn("flash-intel-color-ctm-helper", self.ui)
        self.assertIn("SCAN DDC/CI MONITORS", self.ui)
        self.assertIn("APPLY MONITOR SETTINGS", self.ui)
        self.assertIn("attempted: list[int]", self.ui)
        self.assertIn("for feature in reversed(attempted):", self.ui)
        self.assertIn("Monitor writes were rolled back.", self.ui)
        self.assertIn("parse_detect_output", self.ui)
        self.assertIn("setvcp", self.ui)
        self.assertIn("flash_intel_ddc.py", self.launcher)
        self.assertIn("shell=False", self.ui)
        self.assertIn("subprocess.Popen", self.ui)
        self.assertIn("SYSTEM_KERNEL_HELPER", self.ui)
        self.assertIn("st_uid != 0", self.ui)
        self.assertIn("if os.geteuid() == 0:", self.ui)
        self.assertIn('run([str(system_helper), *arguments]', self.ui)
        self.assertIn("[pkexec, str(system_helper), *arguments]", self.ui)
        self.assertNotIn("[pkexec, *command]", self.ui)
        self.assertNotIn("os.system(", self.ui)
        self.assertNotIn("shell=True", self.ui)


    def test_hue_saturation_controls_apply_live_and_restore_on_login(self):
        for token in (
            "schedule_live_ctm_apply",
            "_ctm_live_apply_id",
            "ctm_restore.restore_saved_ctm_states",
            "flash_intel_ctm_restore",
            "AUTO CONFIGURE & APPLY SAVED SETTINGS",
            "def auto_configure_display",
        ):
            self.assertIn(token.lower(), self.ui.lower())

    def test_ctm_restore_only_applies_against_saved_baseline_and_checks_readback(self):
        manager = (ROOT / "flash_intel_ctm_restore.py").read_text(encoding="utf-8")
        for token in (
            "already-applied",
            "external-change",
            "shared_crtc",
            "verification-failed",
            "compose_saved_adjustment",
            "matrices_close",
        ):
            self.assertIn(token.lower(), manager.lower())

    def test_gpu_scaling_maps_driver_modes_to_nvidia_style_choices(self):
        for token in ("GPU scaling", "Stretched", "Aspect ratio", "No scaling",
                      "scaling_mode_choices", "Full aspect"):
            self.assertIn(token.lower(), self.ui.lower())

    def test_standard_color_sliders_have_debounced_non_persistent_live_preview(self):
        for token in ("schedule_live_color_apply", "_apply_live_color_preview",
                      "RESTORE SAVED COLOR", '["preview"]',
                      "Temporary per-output color preview"):
            self.assertIn(token.lower(), self.ui.lower() + self.launcher.lower())

    def test_custom_resolution_has_separate_test_only_and_persistent_add_actions(self):
        self.assertIn('"TEST CUSTOM RESOLUTION"', self.ui)
        self.assertIn('"ADD RESOLUTION"', self.ui)
        self.assertIn("create_custom_display_mode(persist=False)", self.ui)
        self.assertIn("create_custom_display_mode(persist=True)", self.ui)
        self.assertIn("persist=persist", self.ui)
        self.assertIn("was not saved to your login profile", self.ui)

    def test_custom_resolution_uses_explicit_test_keep_revert_workflow(self):
        for token in ("TEST CUSTOM RESOLUTION", "confirm_display_mode",
                      "Reverting in 15 seconds", "REVERT", "KEEP",
                      "persist=True", "xrandr", "dry_run=True"):
            self.assertIn(token.lower(), self.ui.lower())

    def test_performance_page_inventories_all_hwmon_fans_and_reports_control_support(self):
        backend = ROOT / "flash_fan_control_backend.py"
        self.assertTrue(backend.is_file())
        fan_source = backend.read_text(encoding="utf-8")
        for token in ("def collect_fans", "fan*_input", "pwm", "read-only"):
            self.assertIn(token.lower(), fan_source.lower())
        for token in ("Fan control & cooling", "fan_control_backend.collect_snapshot",
                      "fancontrol", "pwmconfig", "RPM", "firmware"):
            self.assertIn(token.lower(), self.ui.lower() + self.launcher.lower())

    def test_hdr_page_scans_all_connected_drm_outputs_and_reports_actual_edid_support(self):
        for token in ("HDR", "HDR10+", "build_display_hdr",
                      "collect_connector_inventory", "hdr_capabilities",
                      "static_metadata_block", "hdr10_plus_advertised",
                      "all connected DRM outputs", "HDR_OUTPUT_METADATA",
                      "compositor-managed"):
            self.assertIn(token.lower(), self.ui.lower())

    def test_mpv_hdr_hint_modes_are_wayland_and_capability_scoped_not_claimed_as_hdr10_plus_passthrough(self):
        for token in ("video_hdr_mode_var", "target-colorspace-hint=yes",
                      "target-colorspace-hint-mode=", "source", "source-dynamic",
                      "not full HDR10+ metadata passthrough", "is_wayland_session"):
            self.assertIn(token.lower(), self.ui.lower())

    def test_saved_display_profiles_are_restored_after_x11_session_startup_with_bounded_retry(self):
        wrapper = self.launcher.split('cat > "$AUTOSTART_WRAPPER" <<EOF', 1)[1].split("\nEOF", 1)[0]
        self.assertIn("xrandr --query", wrapper)
        self.assertIn("apply --backend auto --quiet", wrapper)
        self.assertIn("attempt", wrapper)
        self.assertIn("XDG_SESSION_TYPE", wrapper)
        self.assertIn("apply_saved_display", self.launcher)
        self.assertIn("display-modes", self.launcher)

    def test_virtual_display_page_uses_eVDI_and_persists_device_count_at_boot(self):
        for token in ("Virtual Displays", "build_virtual_display_controls",
                      "collect_virtual_display_snapshot", "configure-evdi",
                      "initial_device_count", "modules-load.d",
                      "DISABLE BOOT PERSISTENCE", "VKMS", "headless KMS testing"):
            self.assertIn(token.lower(), self.ui.lower())
        backend = (ROOT / "flash_intel_kernel_backend.py").read_text(encoding="utf-8")
        for token in ("configure_evdi_virtual_displays", "disable_evdi_persistence",
                      "EVDI_CONFIG_MARKER", "EVDI_MAX_VIRTUAL_DISPLAYS",
                      "refusing to overwrite an unmanaged configuration"):
            self.assertIn(token.lower(), backend.lower())

    def test_HDR_controls_are_per_monitor_and_do_not_fake_HDR10_plus_enablement(self):
        for token in ("hdr10_plus_advertised", "HDR_OUTPUT_METADATA",
                      "not full HDR10+ metadata passthrough",
                      "sink HDR capability", "compositor-managed display pipeline"):
            self.assertIn(token.lower(), self.ui.lower())

    def test_confirmed_connector_property_values_are_persisted_for_x11_reboot_restore(self):
        for token in ("save-connector-property", "save this connector value for X11 login",
                      "connector setting saved for X11 restoration"):
            self.assertIn(token.lower(), self.ui.lower())



    def test_graphics_page_exposes_documented_intel_linux_controls_and_obs_integration(self):
        backend = (ROOT / "flash_intel_gaming_backend.py").read_text(encoding="utf-8")
        for token in (
            "gamemoderun", "MESA_VK_WSI_PRESENT_MODE", "VKBASALT_CONFIG_FILE",
            "ENABLE_VKBASALT", "vkbasalt", "casSharpness",
            "vulkan_present_mode", "gamemode", "write_vkbasalt_config",
            "find_vkbasalt_layer_manifest", "VK_LAYER_VKBASALT_post_processing",
        ):
            self.assertIn(token.lower(), backend.lower())
        for token in (
            "Request GameMode", "Mesa Vulkan WSI present mode",
            "Vulkan post-processing", "CAS sharpen", "DLS sharpen",
            "FXAA", "SMAA", "OPEN OBS STUDIO", "launch_obs_studio",
            "OBS Studio is the Linux capture/recording integration",
        ):
            self.assertIn(token.lower(), self.ui.lower())
        for token in ("gpu_power", "gpu_core_clock", "gpu_fan",
                      "throttling_status", "present_mode", "refresh_rate"):
            self.assertIn(token.lower(), self.ui.lower() + backend.lower())

    def test_extended_game_profile_settings_are_loaded_saved_and_used_at_launch(self):
        for token in (
            "gaming_gamemode_var", "gaming_vulkan_present_mode_var",
            "gaming_vkbasalt_var", "gaming_vkbasalt_effects_vars",
            "gaming_vkbasalt_cas_sharpness_var", "gamemoderun_path=",
            "vkbasalt_config_path=", "write_vkbasalt_config",
            "gamemode=self.gaming_gamemode_var.get()",
            "vulkan_present_mode=self.gaming_vulkan_present_mode_var.get()",
        ):
            self.assertIn(token.lower(), self.ui.lower())

    def test_vendor_color_panel_exposes_driver_backed_nvidia_and_shared_color_controls(self):
        for token in (
            "build_nvidia_color_controls", "DigitalVibrance",
            "apply_nvidia_color_attribute", "build_vendor_feature_matrix",
            "build_vendor_feature_matrix_card", "VIVID GAMING",
            "DitheringDepth", "AMD Adrenalin-style",
        ):
            self.assertIn(token.lower(), self.ui.lower())
        backend = ROOT / "flash_gpu_color_backend.py"
        self.assertTrue(backend.is_file())
        source = backend.read_text(encoding="utf-8")
        self.assertIn("def build_vendor_feature_matrix", source)
        self.assertIn("def apply_nvidia_color_attribute", source)

    def test_root_kms_ctm_is_fixed_privileged_fallback_not_a_compositor_bypass(self):
        for token in (
            "SYSTEM_KMS_CTM_HELPER", "_run_kms_ctm_helper",
            "probe_kms_ctm", "apply_kms_ctm", "pkexec",
            "compositor owns DRM master",
        ):
            self.assertIn(token.lower(), self.ui.lower())
        helper = ROOT / "flash-intel-kms-ctm.c"
        self.assertTrue(helper.is_file())
        source = helper.read_text(encoding="utf-8")
        for token in (
            "DRM_MODE_OBJECT_CRTC", '"CTM"', "DRM_MODE_ATOMIC_TEST_ONLY",
            "drmSetMaster", "drmIsMaster", "drmModeAtomicCommit",
            "will not override display ownership",
        ):
            self.assertIn(token, source)
        self.assertNotIn("system(", source)
        self.assertNotIn("popen(", source)

    def test_custom_resolution_explains_same_profile_modeline_recreation_at_login(self):
        for token in (
            "full FLASH modeline", "pixel clock", "sync flags",
            "same per-output display-mode profile", "xrandr --newmode",
        ):
            self.assertIn(token.lower(), self.ui.lower())
        for token in ("xrandr --newmode", "xrandr --addmode"):
            self.assertIn(token.lower(), self.launcher.lower())
        docs = ROOT / "docs" / "intel-graphics-nvidia-feature-parity.md"
        self.assertTrue(docs.is_file())
        parity = docs.read_text(encoding="utf-8").lower()
        for token in ("MESA_VK_WSI_PRESENT_MODE", "gamemode", "vkbasalt",
                      "obs studio", "custom modeline profile lifecycle",
                      "nvidia-specific technologies"):
            self.assertIn(token.lower(), parity)


    def test_startup_smoke_test_pumps_the_real_tk_event_loop(self):
        smoke = self.ui.split("def run_startup_smoke_test(", 1)[1].split(
            "\ndef main(", 1
        )[0]
        self.assertIn("app.update()", smoke)
        self.assertIn("app.winfo_viewable()", smoke)

    def test_failed_page_builder_does_not_destroy_the_main_window(self):
        page = self.ui.split("    def show_page(", 1)[1].split(
            "    def detect_gpu(", 1
        )[0]
        self.assertIn("except Exception as exc:", page)
        self.assertIn("STARTUP RECOVERY", page)
        self.assertIn("_log_startup_failure", page)

    def test_startup_log_contains_readable_lines_and_stage_markers(self):
        self.assertIn('stream.write(f"', self.ui)
        self.assertIn("strftime", self.ui)
        self.assertIn("_log_startup_event", self.ui)
        self.assertIn("Tk window mapped", self.ui)
        self.assertIn("0o600", self.ui)

    def test_home_window_is_explicitly_deiconified(self):
        init = self.ui.split("    def __init__(", 1)[1].split(
            "    def _close_control_center(", 1
        )[0]
        self.assertIn("self.deiconify()", init)
        self.assertIn("self.update_idletasks()", init)



if __name__ == "__main__":
    unittest.main()
