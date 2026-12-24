#!/usr/bin/env python3
"""Regression tests for the FLASH Intel Graphics Control Center launch path."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "flash-intel-color.sh"
UI = ROOT / "flash-intel-control-center.py"


class IntelControlCenterStartupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.launcher = LAUNCHER.read_text(encoding="utf-8")
        cls.ui = UI.read_text(encoding="utf-8")

    def test_ui_command_is_a_local_launch_not_an_installer(self):
        branch = self.launcher.split("    ui)", 1)[1].split(
            "\n    save-connector-property)", 1
        )[0]
        runner = self.launcher.split("run_gui() {", 1)[1].split(
            "\nrun_gui_doctor() {", 1
        )[0]
        self.assertIn("run_gui", branch)
        self.assertIn("launch_failure", runner)
        self.assertIn("startup.log", runner)
        self.assertIn("DISPLAY", runner)
        for forbidden in (
            "install_dependencies",
            "install_ui",
            "install_kernel_privileged_helper",
            "install_kms_ctm_helper",
            "install_kernel_restore_service",
            "authorize_sudo",
            "fetch_file ",
            "apt-get ",
        ):
            self.assertNotIn(forbidden, branch)

    def test_navigation_normalizes_hyphenated_page_labels(self):
        show_page = self.ui.split("    def show_page(", 1)[1].split(
            "    def detect_gpu(", 1
        )[0]
        self.assertIn('name.casefold().replace(" ", "_").replace("-", "_")', show_page)
        self.assertIn("builder = getattr(type(self), builder_name, None)", show_page)
        self.assertIn("builder(self)", show_page)
        self.assertIn("if not callable(builder):", show_page)

    def test_fetch_redirects_are_https_only(self):
        fetcher = self.launcher.split("fetch_file() {", 1)[1].split(
            "\ninstall_ui() {", 1
        )[0]
        self.assertIn("--proto-redir '=https'", fetcher)

    def test_launcher_reports_and_logs_desktop_start_failures(self):
        self.assertIn("launch_failure()", self.launcher)
        self.assertIn("startup.log", self.launcher)
        self.assertIn("zenity --error", self.launcher)
        self.assertIn("notify-send --urgency=critical", self.launcher)
        self.assertIn("xmessage -center", self.launcher)

    def test_gui_window_size_adapts_to_the_available_screen(self):
        self.assertIn("winfo_screenwidth()", self.ui)
        self.assertIn("winfo_screenheight()", self.ui)
        self.assertIn("window_width = min(1220", self.ui)
        self.assertIn("window_height = min(820", self.ui)

    def test_gui_closes_even_if_color_preview_rollback_fails(self):
        close = self.ui.split("    def _close_control_center(", 1)[1].split(
            "    def report_callback_exception(", 1
        )[0]
        self.assertIn("except Exception as exc:", close)
        self.assertIn("finally:", close)
        self.assertIn("self.destroy()", close)

    def test_gui_supports_a_real_tk_startup_smoke_test(self):
        self.assertIn("--smoke-test", self.ui)
        self.assertIn("run_startup_smoke_test", self.ui)
        self.assertIn("xvfb-run", (ROOT / ".github/workflows/validate-linux-tools.yml").read_text(
            encoding="utf-8"
        ))

    def test_gui_startup_errors_are_written_to_a_private_state_log(self):
        self.assertIn("startup.log", self.ui)
        self.assertIn("0o600", self.ui)
        self.assertIn("traceback", self.ui)

    def test_startup_smoke_test_exercises_each_top_level_page(self):
        for page in (
            '"Home"', '"Auto-Tune"', '"Graphics"', '"GPU Control"', '"Display"',
            '"Video"', '"Performance"', '"System"', '"Support"', '"Preferences"',
        ):
            self.assertIn(page, self.ui)
        self.assertIn("update_idletasks", self.ui)


    def test_piped_installer_installs_a_real_launcher_instead_of_copying_bash(self):
        function = self.launcher.split("install_launcher_copy() {", 1)[1].split(
            "\nwrite_helper_source()", 1
        )[0]
        self.assertIn('local source="${BASH_SOURCE[0]:-}"', function)
        self.assertIn("LAUNCHER_REPO_URL", function)
        self.assertIn("FLASH_INTEL_COLOR_LAUNCHER_V1", function)
        self.assertIn('bash -n "$download_tmp"', function)
        self.assertNotIn('readlink -f -- "$0"', function)


    def test_desktop_launcher_reports_tk_startup_failures_to_the_user(self):
        branch = self.launcher.split("    ui)", 1)[1].split(
            "\n    save-connector-property)", 1
        )[0]
        runner = self.launcher.split("run_gui() {", 1)[1].split(
            "\nrun_gui_doctor() {", 1
        )[0]
        self.assertIn("run_gui", branch)
        self.assertIn("launch_failure", runner)
        self.assertIn("startup.log", runner)


    def test_root_invocations_return_to_the_original_desktop_user(self):
        helper = self.launcher.split("run_as_desktop_user() {", 1)[1].split(
            "\ninstall_ui()", 1
        )[0]
        self.assertIn("SUDO_USER", helper)
        self.assertIn("getent passwd", helper)
        self.assertIn("sudo -u", helper)
        self.assertIn("XDG_RUNTIME_DIR", helper)
        self.assertIn("DISPLAY", helper)

    def test_install_repairs_and_smoke_tests_the_installed_gui(self):
        branch = self.launcher.split("    install|repair)", 1)[1].split(
            "\n    doctor)", 1
        )[0]
        self.assertLess(branch.index("install_launcher_copy"), branch.index("install_ui"))
        self.assertIn("verify_installed_ui", branch)
        self.assertIn("repair)", self.launcher)
        self.assertIn("doctor)", self.launcher)

    def test_gui_launcher_sets_backend_path_and_captures_startup_log(self):
        runner = self.launcher.split("run_gui() {", 1)[1].split(
            "\nrun_gui_doctor() {", 1
        )[0]
        self.assertIn("PYTHONPATH", runner)
        self.assertIn("PYTHONUNBUFFERED", runner)
        self.assertIn("startup.log", runner)
        self.assertIn("DISPLAY", runner)
        self.assertIn("resolve_tk_python", runner)

    def test_doctor_checks_display_and_runs_gui_smoke_test(self):
        doctor = self.launcher.split("run_gui_doctor() {", 1)[1].split(
            "\n\nmain()", 1
        )[0]
        smoke = self.launcher.split("run_ui_smoke_test() {", 1)[1].split(
            "\nverify_installed_ui()", 1
        )[0]
        self.assertIn("DISPLAY", doctor)
        self.assertIn("WAYLAND_DISPLAY", doctor)
        self.assertIn("resolve_tk_python", doctor)
        self.assertIn("--smoke-test", smoke)
        self.assertIn("tkinter", self.launcher)



    def test_dependency_checks_select_a_python_with_working_tk(self):
        dependencies = self.launcher.split("install_dependencies() {", 1)[1].split(
            "\nfetch_file()", 1
        )[0]
        self.assertIn("resolve_tk_python", dependencies)
        self.assertNotIn("python3 -c 'import tkinter'", dependencies)

    def test_root_reentry_sanitizes_xdg_paths_and_repairs_flash_owned_permissions(self):
        helper = self.launcher.split("run_as_desktop_user() {", 1)[1].split(
            "\ninstall_ui()", 1
        )[0]
        self.assertIn("stat -c %u", helper)
        self.assertIn("chown -hR", helper)
        self.assertIn("XDG_CONFIG_HOME", helper)
        self.assertIn("XDG_DATA_HOME", helper)
        self.assertIn("XDG_STATE_HOME", helper)
        self.assertIn("/run/user/$uid", helper)
        self.assertIn('! -L "$desktop_home/.config"', helper)
        self.assertIn('! -L "$desktop_home/.local"', helper)
        self.assertIn('! -L "$desktop_home/Desktop"', helper)
        self.assertIn('mktemp "/tmp/flash-intel-color-user-launcher.', helper)
        self.assertIn("Ignoring XAUTHORITY", helper)



if __name__ == "__main__":
    unittest.main()
