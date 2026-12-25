#!/usr/bin/env python3
"""Regression tests for the FLASH Kali Windows 10 Light OLED performance profile."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash-windows10-light-oled-legacy.sh"
PROFILE = ROOT / "flash-oled-dark-mode-kali.sh"


class Windows10LightOLEDPerformanceTests(unittest.TestCase):
    def test_script_parses_and_documents_performance_mode(self):
        syntax = subprocess.run(
            ["bash", "-n", str(SCRIPT)], capture_output=True, text=True, check=False
        )
        self.assertEqual(syntax.returncode, 0, syntax.stderr)
        help_result = subprocess.run(
            ["bash", str(SCRIPT), "help"], capture_output=True, text=True, check=False
        )
        self.assertEqual(help_result.returncode, 0, help_result.stderr)
        for option in ("--performance", "performance enable", "performance status",
                       "performance restore", "thermal", "DWM/Picom"):
            self.assertIn(option.lower(), help_result.stdout.lower())

    def test_kali_arch_mint_theme_uses_true_oled_black_and_preserves_kali_identity(self):
        source = PROFILE.read_text(encoding="utf-8")
        for token in (
            "# FLASH_ARCH_KALI_MINT_OLED_V1",
            "#000000",
            "#080D13",
            "#101923",
            "#1793D1",
            "#38BDF8",
            "#87CF3E",
            "#E6EDF3",
            "prefer-dark",
            "gtk3_css() {",
            "gtk4_css() {",
            "write_gtk_profile() {",
            "write_kali_terminal() {",
            "write_arch_kali_mint_mousepad() {",
            "write_oled_wallpaper() {",
            "apply_arch_kali_mint_desktop() {",
            "choose_arch_kali_mint_assets() {",
        ):
            self.assertIn(token, source)
        self.assertIn("@define-color flash_bg #000000;", source)
        self.assertIn("Xfce native panel and Kali menu layout are preserved", source)
        self.assertIn("Kali panels, app menus, tools, icons and existing layout were preserved.", source)

        gtk3_start = source.index("gtk3_css() {")
        gtk4_start = source.index("gtk4_css() {", gtk3_start)
        gtk3_css = source[gtk3_start:gtk4_start]
        self.assertIn("background-color: @flash_bg;", gtk3_css)
        self.assertIn("@define-color flash_arch #1793D1;", gtk3_css)
        self.assertIn("@define-color flash_cyan #38BDF8;", gtk3_css)
        self.assertIn("@define-color flash_mint #87CF3E;", gtk3_css)

        apply_body = source[source.index("apply_theme() {"):source.index("\\n}\\n", source.index("apply_theme() {"))]
        self.assertNotIn("write_windows10_icon_theme", apply_body)
        self.assertNotIn("apply_xfce_windows10_taskbar", apply_body)
        self.assertNotIn("choose_visual_assets", apply_body)

    @unittest.skipIf(os.geteuid() == 0, "Installer intentionally refuses to run as root")
    def test_performance_enable_and_restore_use_validated_existing_installer(self):
        with tempfile.TemporaryDirectory(prefix="flash-oled-performance-") as temp:
            root = Path(temp)
            home = root / "home"
            home.mkdir()
            fake_bin = root / "bin"
            fake_bin.mkdir()
            installed = root / "performance-installed"
            log = root / "installer.log"
            installer = root / "performance-installer.sh"
            installer.write_text(
                """#!/usr/bin/env bash
# FLASH_PERFORMANCE_TUNER_INSTALLER_V1
printf '%s\\n' "${1:-install}" >> "$FLASH_FAKE_INSTALL_LOG"
if [[ "${1:-}" == "--uninstall" ]]; then
  rm -f -- "$FLASH_FAKE_PERFORMANCE_MARKER"
else
  touch "$FLASH_FAKE_PERFORMANCE_MARKER"
fi
""",
                encoding="utf-8",
            )
            installer.chmod(0o755)
            (fake_bin / "curl").write_text(
                """#!/usr/bin/env python3
import os, shutil, sys
args = sys.argv[1:]
if "-o" not in args:
    sys.exit(2)
shutil.copyfile(os.environ["FLASH_FAKE_INSTALLER"], args[args.index("-o") + 1])
""",
                encoding="utf-8",
            )
            (fake_bin / "sudo").write_text(
                """#!/usr/bin/env bash
set -e
if [[ "${1:-}" == "-v" ]]; then exit 0; fi
if [[ "${1:-}" == "bash" ]]; then shift; exec bash "$@"; fi
exit 2
""",
                encoding="utf-8",
            )
            (fake_bin / "systemctl").write_text(
                """#!/usr/bin/env bash
set -e
action="${1:-}"
quiet=0
[[ "${2:-}" == "--quiet" ]] && quiet=1
if [[ "$action" == "is-active" || "$action" == "is-enabled" ]]; then
  if [[ -f "$FLASH_FAKE_PERFORMANCE_MARKER" ]]; then
    [[ "$quiet" == 1 ]] || printf 'active\\n'
    exit 0
  fi
  [[ "$quiet" == 1 ]] || printf 'inactive\\n'
  exit 3
fi
exit 2
""",
                encoding="utf-8",
            )
            for executable in fake_bin.iterdir():
                executable.chmod(0o755)
            env = os.environ.copy()
            env.update({
                "HOME": str(home),
                "PATH": str(fake_bin) + os.pathsep + os.environ.get("PATH", ""),
                "FLASH_FAKE_INSTALLER": str(installer),
                "FLASH_FAKE_INSTALL_LOG": str(log),
                "FLASH_FAKE_PERFORMANCE_MARKER": str(installed),
                "GH_TOKEN": "fixture-token-not-a-secret",
            })

            enabled = subprocess.run(
                ["bash", str(SCRIPT), "performance", "enable"],
                env=env, capture_output=True, text=True, check=False,
            )
            self.assertEqual(enabled.returncode, 0, enabled.stdout + enabled.stderr)
            self.assertTrue(installed.is_file())
            self.assertIn("validated", enabled.stdout.lower())

            status = subprocess.run(
                ["bash", str(SCRIPT), "performance", "status"],
                env=env, capture_output=True, text=True, check=False,
            )
            self.assertEqual(status.returncode, 0, status.stdout + status.stderr)
            self.assertIn("active", status.stdout.lower())

            restored = subprocess.run(
                ["bash", str(SCRIPT), "performance", "restore"],
                env=env, capture_output=True, text=True, check=False,
            )
            self.assertEqual(restored.returncode, 0, restored.stdout + restored.stderr)
            self.assertFalse(installed.exists())
            self.assertEqual(log.read_text(encoding="utf-8").splitlines(),
                             ["install", "--uninstall"])

    def test_profile_keeps_existing_power_and_thermal_safeguards_as_source_contract(self):
        source = SCRIPT.read_text(encoding="utf-8")
        for token in (
            "flash-performance-tuner-install.sh",
            "FLASH_PERFORMANCE_TUNER_INSTALLER_V1",
            "sudo -v",
            "systemctl is-active",
            "restore",
        ):
            self.assertIn(token, source)
        self.assertIn("does not overclock", source.lower())
        self.assertIn("thermal", source.lower())


if __name__ == "__main__":
    unittest.main()
