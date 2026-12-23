from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Set-Windows-Legacy-Media.bat"
OLD_SCRIPT = ROOT / "Set-Windows-Legacy-Media.ps1"
README = ROOT / "README.md"
WORKFLOW = ROOT / ".github" / "workflows" / "windows-update-disable-ci.yml"


class WindowsLegacyMediaBatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = SCRIPT.read_text(encoding="utf-8")
        cls.lowered = cls.script.lower()
        cls.readme = README.read_text(encoding="utf-8")
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")

    def test_installer_is_batch_only_and_does_not_launch_powershell(self):
        self.assertTrue(SCRIPT.is_file())
        self.assertFalse(OLD_SCRIPT.exists())
        for forbidden in ("powershell.exe", "pwsh.exe", ".ps1", "invoke-expression"):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, self.lowered)

    def test_has_non_mutating_validation_mode_for_ci(self):
        self.assertIn("--validate", self.lowered)
        self.assertIn("dism.exe", self.lowered)
        self.assertIn("reg.exe", self.lowered)
        self.assertIn("findstr.exe", self.lowered)

    def test_validate_mode_executes_read_only_windows_build_detection(self):
        validation_start = self.lowered.index("\n:validateonly")
        validation_end = self.lowered.index("\n:parsearguments", validation_start)
        validation = self.lowered[validation_start:validation_end]
        self.assertIn('set "log=nul"', validation)
        self.assertIn("call :detectwindowsversion", validation)
        self.assertIn("detected windows build", validation)
        self.assertIn("no registry or windows component changes were made", validation)

    def test_uses_inbox_dism_for_netfx3_and_all_legacy_features(self):
        for feature in ("netfx3", "legacycomponents", "directplay", "mediaplayback", "windowsmediaplayer"):
            with self.subTest(feature=feature):
                self.assertIn(feature, self.lowered)
        self.assertIn("/enable-feature", self.lowered)
        self.assertIn("/all", self.lowered)
        self.assertIn("/norestart", self.lowered)
        self.assertIn("/source:", self.lowered)
        self.assertIn("/limitaccess", self.lowered)

    def test_handles_windows_11_26h1_netfx3_standalone_requirement(self):
        self.assertIn("28000", self.script)
        self.assertIn("dotnet-35-windows-11", self.lowered)
        self.assertIn("standalone installer", self.lowered)

    def test_discovers_and_installs_media_feature_pack_and_wmp_capability(self):
        self.assertIn("media.mediafeaturepack", self.lowered)
        self.assertIn("media.windowsmediaplayer", self.lowered)
        self.assertIn("/get-capabilities", self.lowered)
        self.assertIn("/get-capabilityinfo", self.lowered)
        self.assertIn("/add-capability", self.lowered)
        self.assertIn("install pending", self.lowered)
        self.assertIn("no guessed capability name will be sent to dism", self.lowered)

    def test_never_guesses_an_unlisted_capability_identity(self):
        start = self.lowered.index("\n:discovercapability")
        end = self.lowered.index("\n:enablecapability", start)
        discover = self.lowered[start:end]
        self.assertNotIn('set "found_capability=%~2"', discover)
        self.assertNotIn("Media.MediaFeaturePack~~~~0.0.1.0", discover)
        self.assertIn('call :discovercapability "media.mediafeaturepack"', self.lowered)
        self.assertIn('call :discovercapability "media.windowsmediaplayer"', self.lowered)

    def test_skips_add_capability_when_servicing_backend_cannot_verify_identity(self):
        start = self.lowered.index("\n:enablecapability")
        end = self.lowered.index("\n:getcapabilitystate", start)
        enable = self.lowered[start:end]
        unknown_guard = enable.index('if /i "!capability_state!"=="unknown"')
        add_command = enable.index("/add-capability")
        self.assertLess(unknown_guard, add_command)
        self.assertIn("skipping add-capability rather than sending an unverified identity", enable)

    def test_existing_wmp_executable_is_detected_before_optional_pack_servicing(self):
        start = self.lowered.index("\n:enablemediacomponents")
        end = self.lowered.index("\n:installmediafeaturepack", start)
        routine = self.lowered[start:end]
        exe_lookup = routine.index("windows media player\\wmplayer.exe")
        ready_set = routine.index('set "wmp_ready=1"', exe_lookup)
        pack_call = routine.index("call :installmediafeaturepack")
        self.assertLess(exe_lookup, ready_set)
        self.assertLess(ready_set, pack_call)
        self.assertIn("already present; skipping media-pack installation", routine)

    def test_n_edition_media_pack_falls_back_to_settings_without_aborting_setup(self):
        self.assertIn("ms-settings:optionalfeatures", self.lowered)
        self.assertIn("media feature pack", self.lowered)
        self.assertIn("windows 10 1909 and later", self.lowered)
        self.assertIn("windows media player registration will be retried after restart", self.lowered)
        self.assertIn("if \"!wmp_ready!\"==\"0\"", self.lowered)
        prompt_start = self.lowered.index("\n:promptformediafeaturepack")
        prompt_end = self.lowered.index("\n:installwmpcapability", prompt_start)
        prompt = self.lowered[prompt_start:prompt_end]
        self.assertNotIn('call :fail', prompt)
        self.assertIn('call :warn', prompt)
        self.assertIn('start "" "ms-settings:optionalfeatures"', prompt)

    def test_registers_windows_photo_viewer_in_machine_or_current_user_scope(self):
        self.assertIn("photoviewer.dll", self.lowered)
        self.assertIn("photoviewer.fileassoc", self.lowered)
        self.assertIn("hkcu\\software\\classes", self.lowered)
        self.assertIn("hklm\\software\\classes", self.lowered)
        self.assertIn("registeredapplications", self.lowered)
        self.assertIn("ffe2a43c-56b9-4bf5-9a79-cc6d4285608a", self.lowered)

    def test_photo_viewer_and_wmp_retry_machine_registration_under_system(self):
        self.assertIn("--system-register-photo", self.lowered)
        self.assertIn("--system-register-wmp", self.lowered)
        self.assertIn("/ru system", self.lowered)
        self.assertIn("/rl highest", self.lowered)
        self.assertIn("schtasks.exe", self.lowered)
        self.assertIn("icacls.exe", self.lowered)
        self.assertIn("system registration succeeded", self.lowered)
        self.assertIn("worker.bat", self.lowered)
        self.assertIn('set "system_task_run=%comspec% /d /c ""!system_worker!" !system_switch!""', self.lowered)
        self.assertIn("S-1-5-18", self.script)
        self.assertIn("S-1-5-32-544", self.script)

    def test_registry_write_failure_logs_actual_exit_code(self):
        self.assertIn("reg_error", self.lowered)
        self.assertIn("exit code", self.lowered)
        self.assertIn("registry operation failed", self.lowered)

    def test_unsupported_default_association_policy_is_explained_without_false_failure(self):
        self.assertIn("dism-imported xml remains available for new profiles", self.lowered)
        self.assertIn("choose defaults for this account in settings", self.lowered)
        self.assertIn('start "" "ms-settings:defaultapps"', self.lowered)
        self.assertIn("policy_supported", self.lowered)

    def test_registers_supported_native_wic_image_extensions(self):
        for extension in (".bmp", ".dib", ".gif", ".ico", ".jfif", ".jpe", ".jpeg", ".jpg", ".jxr", ".png", ".tif", ".tiff", ".wdp"):
            with self.subTest(extension=extension):
                self.assertIn(extension, self.script)

    def test_registers_wmp_video_and_playlist_extensions(self):
        for extension in (
            ".asf", ".asx", ".avi", ".dvr-ms", ".m1v", ".m2ts", ".mpv2", ".m4v", ".mov",
            ".mp4", ".mp4v", ".mpg", ".mpeg", ".mpe", ".wm", ".wmv", ".wmx", ".m3u",
            ".wmd", ".wax", ".wvx", ".wpl", ".3g2", ".3gp", ".3gp2", ".3gpp", ".ivf",
        ):
            with self.subTest(extension=extension):
                self.assertIn(extension, self.script)
        self.assertIn("flash.windowsmediaplayer.", self.lowered)

    def test_wmp_covers_additional_microsoft_documented_video_and_playlist_types(self):
        for extension in (".mpv2", ".m3u"):
            with self.subTest(extension=extension):
                self.assertIn(extension, self.script)
                self.assertGreaterEqual(self.lowered.count(extension), 2)

    def test_generates_machine_default_association_xml_without_userchoice_hacks(self):
        self.assertIn("defaultassociations.xml", self.lowered)
        self.assertIn("/import-defaultappassociations", self.lowered)
        self.assertIn("defaultassociationsconfiguration", self.lowered)
        self.assertNotIn("userchoice", self.lowered)
        self.assertIn("photo_machine", self.lowered)
        self.assertIn("wmp_machine", self.lowered)

    def test_registry_operations_use_64_bit_view_on_64_bit_windows(self):
        self.assertIn("/reg:64", self.lowered)
        self.assertIn("programfiles(x86)", self.lowered)

    def test_directx_is_opt_in_and_never_automatically_downloaded_or_executed(self):
        self.assertIn('set "skip_directx=1"', self.lowered)
        self.assertIn('if /i "%~1"=="--install-directx"', self.lowered)
        directx_start = self.lowered.index("\n:installdirectx")
        directx_end = self.lowered.index("\n:log", directx_start)
        directx = self.lowered[directx_start:directx_end]
        self.assertIn("microsoft.com/en-us/download/details.aspx?id=8109", directx)
        self.assertIn("do not bypass windows defender", directx)
        self.assertNotIn("certutil", directx)
        self.assertNotIn("download.microsoft.com", directx)
        self.assertNotIn("dxsetup.exe", directx)
        self.assertNotIn("/silent", directx)

    def test_reads_currentbuildnumber_with_legacy_fallback_and_diagnostics(self):
        primary = self.lowered.index("/v currentbuildnumber")
        fallback = self.lowered.index("/v currentbuild ")
        self.assertLess(primary, fallback)
        self.assertGreaterEqual(self.lowered.count("!regview!"), 4)
        self.assertIn("currentbuildnumber registry query", self.lowered)
        self.assertIn("currentbuild registry query", self.lowered)
        self.assertIn("^[0-9][0-9]*", self.script)

    def test_uses_buildlabex_and_cmd_ver_when_currentbuild_values_are_missing(self):
        current_build_fallback = self.lowered.index("/v currentbuild ")
        buildlab_fallback = self.lowered.index("/v buildlabex")
        ver_fallback = self.lowered.index("in ('ver')")
        fatal = self.lowered.index("could not determine the windows build")
        self.assertLess(current_build_fallback, buildlab_fallback)
        self.assertLess(buildlab_fallback, ver_fallback)
        self.assertLess(ver_fallback, fatal)
        self.assertIn("tokens=3 delims=.", self.lowered)
        self.assertIn("tokens=2 delims=[]", self.lowered)
        self.assertIn("buildlabex registry query", self.lowered)
        self.assertIn("cmd ver fallback", self.lowered)

    def test_handles_reboot_exit_codes_and_pauses_on_fatal_error(self):
        self.assertIn("3010", self.script)
        self.assertIn("1641", self.script)
        self.assertIn("restart_required", self.lowered)
        self.assertIn("press enter to close this window", self.lowered)
        self.assertIn("pause", self.lowered)
        self.assertRegex(self.lowered, r"(?s)pause.{0,160}exit /b 1")

    def test_writes_logs_and_reports_failed_command_exit_codes(self):
        self.assertIn("%programdata%\\flash\\logs", self.lowered)
        self.assertIn("errorlevel", self.lowered)
        self.assertIn("exit /b", self.lowered)
        self.assertIn("dism_log", self.lowered)
        self.assertIn("windows-legacy-media-dism-", self.lowered)

    def test_netfx_source_path_is_accepted_and_quoted(self):
        self.assertIn("--netfx-source", self.lowered)
        self.assertIn("netfx_source", self.lowered)
        self.assertIn("/source:", self.lowered)

    def test_readme_documents_batch_entrypoint_and_no_powershell_dependency(self):
        section_start = self.readme.index("## Windows legacy media and DirectX setup")
        section_end = self.readme.find("\n## ", section_start + 3)
        section = self.readme[section_start:section_end if section_end != -1 else None]
        self.assertIn("Set-Windows-Legacy-Media.bat", section)
        self.assertIn("batch", section.lower())
        self.assertIn("does not call powershell", section.lower())
        self.assertIn("--netfx-source", section)
        self.assertIn("CurrentBuildNumber", section)
        self.assertIn("falls back to", section)
        self.assertIn("never guesses an unlisted capability name", section.lower())
        self.assertIn("optional features interface", section.lower())
        self.assertIn("BuildLabEx", section)
        self.assertIn("cmd.exe ver", section.lower())
        self.assertNotIn("Set-Windows-Legacy-Media.ps1", section)

    def test_ci_runs_batch_validation_and_contract_tests(self):
        self.assertIn('"Set-Windows-Legacy-Media.bat"', self.workflow)
        self.assertIn("--validate", self.workflow)
        self.assertIn("tests/test_windows_legacy_media.py", self.workflow)
        self.assertNotIn('"Set-Windows-Legacy-Media.ps1"', self.workflow)


if __name__ == "__main__":
    unittest.main()
