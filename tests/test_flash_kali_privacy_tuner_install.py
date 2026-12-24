import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "install-flash-kali-privacy-tuner.sh"


class PrivacyTunerInstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = INSTALLER.read_text(encoding="utf-8")

    def test_installer_has_stable_identity_and_bash_shebang(self):
        self.assertTrue(self.source.startswith("#!/usr/bin/env bash\n"))
        self.assertIn("FLASH_KALI_PRIVACY_TUNER_INSTALLER_V5", self.source)

    def test_installer_fetches_only_from_official_https_repository(self):
        self.assertIn("RAW_BASE='https://raw.githubusercontent.com/flashhez777/linux-tools/feature/kali-privacy-tuner'", self.source)
        self.assertNotIn("FLASH_RAW_BASE", self.source)
        self.assertNotIn("Only the official raw.githubusercontent.com/flashhez777/linux-tools path is accepted", self.source)
        self.assertIn("--proto '=https' --tlsv1.2", self.source)
        self.assertIn("assets/flash-kali-privacy-tuner.tar.xz", self.source)
        self.assertIn("tar -xJf", self.source)

    def test_installer_is_safe_when_piped_to_bash_from_stdin(self):
        self.assertNotIn("BASH_SOURCE", self.source)
        self.assertNotIn("SCRIPT_DIR=", self.source)
        self.assertNotIn("FLASH_RAW_BASE", self.source)
        self.assertNotIn('[[ "$RAW_BASE" ==', self.source)
        self.assertIn('"$RAW_BASE/assets/flash-kali-privacy-tuner.tar.xz"', self.source)

    def test_feature_branch_payload_url_is_unambiguous_without_sudo_environment_forwarding(self):
        self.assertEqual(
            self.source.count("RAW_BASE='https://raw.githubusercontent.com/flashhez777/linux-tools/feature/kali-privacy-tuner'"),
            1,
        )
        self.assertNotIn("official raw.githubusercontent.com", self.source)

    def test_installer_help_runs_when_source_is_piped_to_bash_stdin(self):
        proc = subprocess.run(
            ["bash", "-s", "--", "--help"],
            input=self.source,
            text=True,
            capture_output=True,
            timeout=10,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("--profile strict|balanced", proc.stdout)
        self.assertIn("--keep-reporters", proc.stdout)
        self.assertIn("--no-resist-fingerprinting", proc.stdout)
        self.assertIn("--no-ublock", proc.stdout)

    def test_installer_checks_archive_hash_before_extracting_payload(self):
        self.assertIn("ARCHIVE_SHA256=", self.source)
        self.assertIn("sha256sum --check --status", self.source)
        self.assertLess(self.source.index("sha256sum --check --status"), self.source.index("tar -xJf"))

    def test_installer_bootstraps_required_download_and_archive_dependencies(self):
        self.assertIn("ensure_dependencies", self.source)
        self.assertIn("curl", self.source)
        self.assertIn("xz-utils", self.source)
        self.assertIn("ca-certificates", self.source)
        self.assertIn("apt-get install -y --no-install-recommends", self.source)

    def test_installer_bootstraps_dconf_cli_when_gnome_privacy_schema_is_present(self):
        self.assertIn("org.gnome.desktop.privacy.gschema.xml", self.source)
        self.assertIn("command -v dconf", self.source)
        self.assertIn("missing+=(dconf-cli)", self.source)

    def test_installer_verifies_applied_configuration_after_automatic_setup(self):
        self.assertIn("PROFILE='strict'", self.source)
        self.assertIn('"$COMMAND_PATH" apply --profile "$PROFILE"', self.source)
        self.assertIn("APPLY_FLAGS+=(--remove-reporters)", self.source)
        self.assertIn("APPLY_FLAGS+=(--resist-fingerprinting)", self.source)
        self.assertIn("APPLY_FLAGS+=(--install-ublock)", self.source)
        self.assertIn('[[ "$EUID" -eq 0 ]] || fail', self.source)
        self.assertIn('"$COMMAND_PATH" status', self.source)
        self.assertIn("Configuration verification", self.source)

    def test_installer_validates_engine_before_installing(self):
        self.assertIn('INSTALL_ID = \\"$ENGINE_ID\\"', self.source)
        self.assertIn("python3 -m py_compile", self.source)
        self.assertIn('python3 "$SOURCE" --help', self.source)

    def test_install_applies_reversible_default_profile_unless_install_only(self):
        self.assertIn("AUTO_APPLY=1", self.source)
        self.assertIn("PROFILE='strict'", self.source)
        self.assertIn('"$COMMAND_PATH" apply --profile "$PROFILE"', self.source)
        self.assertIn("AUTO_REMOVE_REPORTERS=1", self.source)
        self.assertIn("ENABLE_RESIST_FINGERPRINTING=1", self.source)
        self.assertIn("INSTALL_UBLOCK=1", self.source)
        self.assertIn("--install-only|--no-apply", self.source)

    def test_uninstaller_restores_before_removing_owned_files(self):
        restore = self.source.index('"$COMMAND_PATH" restore')
        engine_remove = self.source.index('rm -f -- "$ENGINE_PATH"')
        self.assertLess(restore, engine_remove)
        self.assertIn("Recovery state remains", self.source)
        self.assertIn("FLASH_KALI_PRIVACY_TUNER_LAUNCHER_V1", self.source)

    def test_installer_does_not_claim_the_archive_is_cryptographically_signed(self):
        self.assertIn("SHA-256-pinned repository source bundle", self.source)
        self.assertNotIn("signed-official-repository", self.source)

    def test_uninstaller_log_uses_correct_flash_brand_name(self):
        self.assertIn("Uninstalled; non-FLASH files were preserved.", self.source)
        self.assertNotIn("non-FLASE files", self.source)

    def test_non_flash_files_are_preserved(self):
        self.assertIn("Refusing to overwrite a non-FLASH engine", self.source)
        self.assertIn("Refusing to overwrite a non-FLASH command", self.source)


if __name__ == "__main__":
    unittest.main()
