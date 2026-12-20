import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README_FILE = ROOT / "README.md"
BAT = ROOT / "Vain-12-Finalize.bat"
CONFIG_PS = ROOT / "Executables" / "Apply-VainConfiguration.ps1"
APPS_PS = ROOT / "Executables" / "Install-VainCommonApps.ps1"
NPP_INSTALLER = ROOT / "Executables" / "NotepadPlusPlus-Install-Configure-ReplaceNotepad.bat"
CONNECTIVITY_PS = ROOT / "Executables" / "Disable-VainConnectivity.ps1"
GAMING_PS = ROOT / "Executables" / "Apply-VainGamingProfile.ps1"
TIMER_PS = ROOT / "Executables" / "Invoke-VainDynamicTimerResolution.ps1"
MEMDRAIN_PS = ROOT / "Executables" / "Invoke-VainMemDrain.ps1"
KERNEL_SYMBOLS_JS = ROOT / "Executables" / "Inspect-VainKernelSymbols.js"
PROFILE_VERIFY_PS = ROOT / "Executables" / "Verify-VainPlaybookProfiles.ps1"
ASSET_VERIFY_PS = ROOT / "Executables" / "Verify-VainAssets.ps1"
CLEANUP_PS = ROOT / "Executables" / "Remove-VainSetupArtifacts.ps1"

class VainFinalizeContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.readme = README_FILE.read_text(encoding="utf-8")
        cls.bat = BAT.read_text(encoding="utf-8")
        cls.config = CONFIG_PS.read_text(encoding="utf-8")
        cls.apps = APPS_PS.read_text(encoding="utf-8")
        cls.npp = NPP_INSTALLER.read_text(encoding="utf-8")
        cls.connectivity = CONNECTIVITY_PS.read_text(encoding="utf-8")
        cls.gaming = GAMING_PS.read_text(encoding="utf-8")
        cls.timer = TIMER_PS.read_text(encoding="utf-8")
        cls.memdrain = MEMDRAIN_PS.read_text(encoding="utf-8")
        cls.kernel_symbols = KERNEL_SYMBOLS_JS.read_text(encoding="utf-8")
        cls.profile_verify = PROFILE_VERIFY_PS.read_text(encoding="utf-8")
        cls.asset_verify = ASSET_VERIFY_PS.read_text(encoding="utf-8")
        cls.cleanup = CLEANUP_PS.read_text(encoding="utf-8")

    def _json_block(self, variable):
        pattern = r"\$" + re.escape(variable) + r"\s*=\s*@'\r?\n(.*?)\r?\n'@"
        match = re.search(pattern, self.config, re.S)
        self.assertIsNotNone(match, f"Missing {variable} JSON block")
        return json.loads(match.group(1))

    def test_every_staged_asset_is_git_blob_pinned(self):
        expected = {
            "Apply-VainConfiguration.ps1": "7e360f93c7dba771a3e1183f12aeedb4d0ce9ec4",
            "Apply-VainGamingProfile.ps1": "dc39a996a1a7bfeef0250218fc02077bbb4555c2",
            "Apply-VainUserPicture.ps1": "26bb9867c036ff499af58a4869a120a7227fc221",
            "Disable-VainConnectivity.ps1": "24fb3a1c36cb30ce373342b05785a8aa91ab08b4",
            "Inspect-VainKernelSymbols.js": "b4aae4833a0f96e80cb8af6eb72ce2bd277a8053",
            "Install-VainCommonApps.ps1": "509533c34b0048627fe451bd534bcb7f95289d5b",
            "Invoke-VainDynamicTimerResolution.ps1": "be773b78721f086a4f5a0835a387457a975d87a6",
            "Invoke-VainMemDrain.ps1": "907e2f598d3f573668a6815864fb0dc3881ea532",
            "NotepadPlusPlus-Install-Configure-ReplaceNotepad.bat": "b8bd223d6063ad37fa0a507d84c049e8907a81a0",
            "RunAsTi.reg": "d8523ace2f90cc72aceddee71ae13f782eb9f750",
            "Remove-VainSetupArtifacts.ps1": "55a0e166fb4e2d46dd53214fe5c12743afb392db",
            "SetFileTypeAssociation.ps1": "ac8c0c724f14a0cd82f8b3b95d3730baa29d6ccc",
            "THIRD-PARTY-NOTICES.txt": "de07b51b845565f3257e8fb27e7017703caaa57b",
            "Verify-VainPlaybookProfiles.ps1": "a3b60566460bb08bbb3a68c881c9ef4161d8f259",
            "blank.ico": "f6748fae0aa1bae5c7cb2c4000b9ab71dc30a103",
            "hosts": "f21cae7c27bd451eeac62ebacec18d09006dd7b2",
            "user.png": "4f29c463d1f869ba28c5d388337fa83322bacea6",
            "vain.pow": "5956fa3ec20035ce3e1506f4ba93c86b8942ed7c",
            "wallpaper.jpg": "633142fab00807251f36f4e695ca2b4339ef25cf",
        }
        for name, blob_sha in expected.items():
            self.assertIn(f"'{name}' = '{blob_sha}'", self.asset_verify)

    def test_elevated_finalizer_uses_acl_protected_programdata_assets_and_stage_paths(self):
        self.assertIn('set "ASSET_DIR=%VAIN_ROOT%\\Assets"', self.bat)
        self.assertIn('set "ASSET_STAGE_DIR=%VAIN_STAGING_ROOT%\\Vain-12-Finalize-%VAIN_STAGE_ID%"', self.bat)
        self.assertIn("Set-VainDirectoryAcl $env:ASSET_DIR $true", self.bat)
        self.assertIn("Set-VainDirectoryAcl $env:ASSET_STAGE_DIR $false", self.bat)
        self.assertIn("S-1-5-32-544", self.bat)
        self.assertIn("S-1-5-18", self.bat)
        self.assertIn("S-1-5-32-545", self.bat)
        self.assertIn("FileAttributes]::ReparsePoint", self.bat)
        self.assertIn("Unsafe VAIN profile destination", self.bat)
        self.assertIn("Reparse point inside VAIN assets", self.bat)
        self.assertIn("function Set-VainAssetAcl", self.bat)
        self.assertIn("Set-VainAssetAcl $env:ASSET_DIR", self.bat)
        self.assertIn("Get-ChildItem -LiteralPath $env:ASSET_DIR -Force -Recurse", self.bat)
        self.assertIn("$inheritance = if ($item.PSIsContainer)", self.bat)
        self.assertIn("[Security.AccessControl.InheritanceFlags]::ContainerInherit", self.bat)
        self.assertIn("[Security.AccessControl.InheritanceFlags]::ObjectInherit", self.bat)
        self.assertIn("$rights,$inheritance,[Security.AccessControl.PropagationFlags]::None", self.bat)
        self.assertNotIn('set "ASSET_DIR=%~dp0Executables"', self.bat)
        self.assertNotIn('set "ASSET_STAGE_DIR=%TEMP%', self.bat)
        self.assertIn('set "UPDATER_FILE=%ASSET_STAGE_DIR%\\VainUpdater.exe"', self.bat)
        self.assertIn('set "VAIN_VIEWER_TEMP=%ASSET_STAGE_DIR%\\VainViewer-v1.0.2.exe"', self.bat)

    def test_asset_pipeline_stages_verifies_then_promotes_every_file(self):
        self.assertIn("ASSET_STAGE_DIR", self.bat)
        self.assertIn("Verify-VainAssets.ps1", self.bat)
        verify = self.bat.index('-AssetDirectory "%ASSET_STAGE_DIR%"')
        promote = self.bat.index('move /y "%ASSET_STAGE_DIR%\\%%F" "%ASSET_DIR%\\%%F"')
        self.assertLess(verify, promote)
        self.assertNotIn('if not exist "%ASSET_DIR%\\%%F"', self.bat)
        self.assertIn("ASSET_VERIFY_HELPER_GIT_SHA1=", self.bat)

    def test_vain_tools_pinned_release_manifest_covers_all_components_and_installs_them(self):
        manifest_match = re.search(
            r"\$ExpectedVainTools\s*=\s*\[ordered\]@\{([\s\S]*?)\n\}",
            self.asset_verify,
        )
        self.assertIsNotNone(manifest_match)
        manifest_items = re.findall(r"'([^']+)'\s*=\s*'([0-9a-f]{40})'", manifest_match.group(1))
        self.assertEqual(len(manifest_items), 35)
        manifest_paths = {path.lower().replace("\\", "/") for path, _ in manifest_items}
        for required in ("vain tools.exe", "vain toolbox.exe", "vain governor.exe",
                         "vain start.exe", "vainshell.dll", "vainwindows.dll",
                         "microsoft.windowsappruntime.dll", "third-party-notices.txt",
                         "license.txt", "en-us/microsoft.ui.xaml.dll.mui"):
            self.assertIn(required, manifest_paths)
        self.assertIn("$ExpectedVainToolsCommit = '9f63f864e092b46ad802d89e65f1481af483a069'", self.asset_verify)
        self.assertIn("function Install-VainToolsPinnedComponents", self.asset_verify)
        self.assertIn("Assert-GitBlob -LiteralPath $stagePath", self.asset_verify)
        self.assertIn("Assert-GitBlob -LiteralPath $targetPath", self.asset_verify)
        self.assertIn("-InstallVainToolsComponents", self.bat)
        self.assertIn("-VainToolsStageDirectory", self.bat)
        self.assertIn("35 pinned Vain Tools components", self.bat)

    def test_vain_updater_is_immutable_and_blob_verified_before_execution(self):
        self.assertIn("VAIN_TOOLS_COMMIT=9f63f864e092b46ad802d89e65f1481af483a069", self.bat)
        self.assertIn("UPDATER_GIT_BLOB_SHA1=64d32fd0e0cd1c6d1393e36a06b6422c03235097", self.bat)
        self.assertIn("raw.githubusercontent.com/flashhez/VainTools/%VAIN_TOOLS_COMMIT%/VainUpdater.exe", self.bat)
        self.assertIn('-ExpectedGitBlobSha1 "%UPDATER_GIT_BLOB_SHA1%"', self.bat)
        self.assertNotIn("raw.githubusercontent.com/flashhez/VainTools/main/VainUpdater.exe", self.bat)
        verify = self.bat.index('-ExpectedGitBlobSha1 "%UPDATER_GIT_BLOB_SHA1%"')
        launch = self.bat.index("Start-Process -FilePath $env:UPDATER_FILE")
        self.assertLess(verify, launch)
        self.assertIn("Vain Tools.exe", self.asset_verify)
        self.assertIn("Vain Toolbox.exe", self.asset_verify)
        self.assertIn("-InstallVainToolsComponents", self.bat)

    def test_common_apps_helper_returns_failure_when_any_package_failed(self):
        self.assertIn("if ($script:Failures -gt 0)", self.apps)
        self.assertIn("exit 1", self.apps)
        self.assertIn("exit 0", self.apps)

    def test_finalizer_aggregates_nonfatal_warnings_in_final_exit_code(self):
        self.assertIn('set "VAIN_WARNINGS=0"', self.bat)
        self.assertIn("set /a VAIN_WARNINGS+=1", self.bat)
        self.assertIn('if "%VAIN_WARNINGS%"=="0"', self.bat)
        self.assertIn('set "VAIN_EXIT_CODE=2"', self.bat)

    def test_scoped_cleanup_is_always_run_and_does_not_clear_system_diagnostics(self):
        self.assertIn("Remove-VainSetupArtifacts.ps1", self.bat)
        self.assertIn("-PurgeRollbackState", self.bat)
        self.assertNotIn("/aggressive-cleanup", self.bat)
        self.assertNotIn("vssadmin.exe delete shadows", self.bat)
        self.assertNotIn("wevtutil.exe cl", self.bat)
        cleanup = self.bat.index(":VAIN_CLEANUP")
        helper = self.bat.index('powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%CLEANUP_HELPER%"', cleanup)
        final_exit = self.bat.index("endlocal & exit /b", cleanup)
        self.assertLess(helper, final_exit)
        self.assertIn("Windows Event Logs and Volume Shadow Copies are intentionally preserved", self.cleanup)

    def test_perf_counter_rebuild_preserves_two_source_runs_and_reports_errors(self):
        self.assertIn("for /l %%I in (1,1,2)", self.bat)
        self.assertIn("lodctr.exe /r", self.bat)
        self.assertIn("winmgmt.exe /resyncperf", self.bat)
        self.assertGreaterEqual(self.bat.count("if errorlevel 1"), 4)

    def test_shortcut_error_path_is_not_duplicated_and_task_launch_is_verified(self):
        self.assertEqual(self.bat.count("[ERROR] Could not create all Vain Desktop and Start Menu shortcuts."), 1)
        self.assertIn("Get-Process -Name 'Vain Tools'", self.bat)
        self.assertIn("The Vain Tools process did not remain running", self.bat)

    def test_vain_artifact_cleanup_removes_only_known_generated_logs_backups_and_caches(self):
        for token in (
            "PowerPlanBackups",
            "ConnectivityLockdown",
            "GamingProfile",
            "timer-calibration.json",
            "timer-calibration.csv",
            "TimerResolution.log",
            "MemDrain.log",
            "connectivity.log",
            "NotepadPlusPlusSetup",
            "Vain-Apps-Install",
            "VainUpdater-*.exe",
            "VainViewer-v1.0.2-*.exe",
            "Configuration\\vain",
        ):
            self.assertIn(token, self.cleanup)
        self.assertIn("Vain\\PowerPlanImports", self.cleanup)
        self.assertIn("active-vain-guid.txt", self.cleanup)
        self.assertIn("Assets", self.cleanup)
        self.assertIn("Windows Event Logs and Volume Shadow Copies are intentionally preserved", self.cleanup)
        self.assertIn("Power-plan exports and gaming-profile rollback state were removed", self.cleanup)
        self.assertIn("[switch]$PurgeRollbackState", self.cleanup)
        self.assertIn("if ($PurgeRollbackState)", self.cleanup)
        self.assertIn("active connectivity snapshot", self.cleanup)
        self.assertNotIn("Remove-VainOwnedPath -LiteralPath (Join-Path $connectivityRoot 'state.json')", self.cleanup)
        self.assertNotIn("state.restored-*.json", self.cleanup)

    def test_finalizer_invokes_cleanup_helper_on_all_exit_paths_and_hash_pins_it(self):
        self.assertIn("CLEANUP_HELPER_GIT_SHA1=", self.bat)
        self.assertIn("Remove-VainSetupArtifacts.ps1", self.bat)
        self.assertIn('if exist "%CLEANUP_HELPER%"', self.bat)
        cleanup_label = self.bat.index(":VAIN_CLEANUP")
        helper_call = self.bat.index('powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%CLEANUP_HELPER%"', cleanup_label)
        end_local = self.bat.index("endlocal & exit /b", cleanup_label)
        self.assertLess(helper_call, end_local)
        self.assertIn("'Remove-VainSetupArtifacts.ps1' = '55a0e166fb4e2d46dd53214fe5c12743afb392db'", self.asset_verify)

    def test_standalone_conversion_does_not_require_ame_or_bundle_playbook_package(self):
        self.assertIn("No AME Wizard installation or .apbx package is required", self.readme)
        self.assertIn("The official YAML profiles are downloaded at runtime", self.readme)
        for token in ("AMEWizard.exe", "AME Wizard.exe", ".apbx"):
            self.assertNotIn(token, self.bat)

    def test_native_profile_coverage_and_security_exclusions_are_documented(self):
        for token in (
            "01-setup.yml",
            "02-security.yml",
            "03-apps.yml",
            "04-debloat.yml",
            "05-services.yml",
            "06-performance.yml",
            "07-scheduled-tasks.yml",
            "08-tweaks.yml",
            "09-privacy.yml",
            "10-explorer.yml",
            "11-system.yml",
            "12-finalize.yml",
            "13-network.yml",
            "Defender",
            "UAC",
            "CPU mitigations",
            "not a one-to-one execution of all 13 upstream profiles",
        ):
            self.assertIn(token, self.readme)

    def test_all_common_playbook_registry_values_are_embedded(self):
        actions = self._json_block("RegistryActionsJson")
        counts = {}
        for item in actions:
            counts[item["Group"]] = counts.get(item["Group"], 0) + 1
        self.assertEqual(counts, {"01-setup": 20, "03-apps": 273})

    def test_all_playbook_assets_and_existing_notepad_method_are_staged(self):
        for file_name in (
            "vain.pow",
            "SetFileTypeAssociation.ps1",
            "user.png",
            "blank.ico",
            "RunAsTi.reg",
            "hosts",
            "wallpaper.jpg",
            "Apply-VainUserPicture.ps1",
            "Apply-VainConfiguration.ps1",
            "Apply-VainGamingProfile.ps1",
            "Invoke-VainDynamicTimerResolution.ps1",
            "Invoke-VainMemDrain.ps1",
            "Inspect-VainKernelSymbols.js",
            "Install-VainCommonApps.ps1",
            "NotepadPlusPlus-Install-Configure-ReplaceNotepad.bat",
            "Remove-VainSetupArtifacts.ps1",
            "Verify-VainPlaybookProfiles.ps1",
        ):
            self.assertIn(file_name, self.bat)

    def test_wallpaper_is_checked_against_pinned_git_blob(self):
        self.assertIn("'wallpaper.jpg' = '633142fab00807251f36f4e695ca2b4339ef25cf'", self.asset_verify)
        self.assertIn("Executables/wallpaper.jpg", self.bat) if "Executables/wallpaper.jpg" in self.bat else self.assertIn("wallpaper.jpg", self.bat)

    def test_vain_viewer_is_hash_pinned_and_installed_in_vain_folder(self):
        self.assertIn("VainViewer.exe", self.bat)
        self.assertIn('set "VAIN_VIEWER_PATH=%VAIN_DIR%\VainViewer.exe"', self.bat)
        self.assertIn("276B51064757A26940AC6ECDE7ABAC4C6DA1AA948BBD480E881CC3551B1811A8", self.bat.upper())
        self.assertIn("@{Name='Vain Viewer';File='VainViewer.exe'}", self.bat)
        self.assertIn("$app.Name+'.lnk'", self.bat)

    def test_vain_tools_uses_highest_privilege_logon_task_and_explorer_restart(self):
        self.assertIn("-RunLevel Highest", self.bat)
        self.assertIn("Register-ScheduledTask -TaskName 'Vain Tools'", self.bat)
        self.assertIn("Start-ScheduledTask -TaskName 'Vain Tools'", self.bat)
        self.assertIn("Stop-Process -Force", self.bat)
        self.assertIn("explorer.exe", self.bat)
        self.assertNotIn("CurrentVersion\\Run", self.bat)

    def test_all_finalization_stages_are_numbered_in_execution_order(self):
        stages = [int(value) for value in re.findall(r"echo \[(\d+)/18\]", self.bat)]
        self.assertEqual(stages, list(range(1, 19)))
        self.assertIn("[DONE] VAIN finalization completed. Generated VAIN logs, backup state, temporary folders and caches were removed.", self.bat)
        self.assertIn("VAIN finalization completed with warnings", self.bat)

    def test_connectivity_lockdown_is_the_last_stage_after_all_downloads(self):
        self.assertIn("Disable-VainConnectivity.ps1", self.bat)
        self.assertRegex(self.bat, r"ASSET_COMMIT=[0-9a-f]{40}")
        helper_invocation = 'powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%CONNECTIVITY_HELPER%"'
        self.assertIn(helper_invocation, self.bat)
        stage18 = self.bat.index("echo [18/18]")
        self.assertLess(self.bat.index("VainViewer v1.0.2"), stage18)
        self.assertLess(self.bat.index("Start-ScheduledTask -TaskName 'Vain Tools'"), stage18)
        self.assertLess(stage18, self.bat.index(helper_invocation))
    def test_connectivity_lockdown_targets_wireless_wwan_wan_miniports_and_bluetooth(self):
        for token in ("Wi-?Fi", "Wireless", "WAN Miniport", "WWAN", "Mobile Broadband", "Bluetooth"):
            self.assertIn(token, self.connectivity)
        self.assertIn("Get-PnpDevice -Class Net", self.connectivity)
        self.assertIn("Get-PnpDevice -Class Bluetooth", self.connectivity)
        self.assertIn("Disable-PnpDevice", self.connectivity)
        self.assertIn("Disable-NetAdapter", self.connectivity)

    def test_connectivity_lockdown_disables_scoped_services(self):
        for service in ("WlanSvc", "WwanSvc", "bthserv", "BTAGService", "BthAvctpSvc", "RasMan", "RasAuto", "SstpSvc"):
            self.assertIn(service, self.connectivity)
        self.assertIn("BluetoothUserService_", self.connectivity)
        self.assertIn("StartupType Disabled", self.connectivity)

    def test_connectivity_service_stop_does_not_force_stop_unrelated_dependents(self):
        self.assertIn("Stop-Service -Name $service.Name -ErrorAction Stop", self.connectivity)
        self.assertNotIn("Stop-Service -Name $service.Name -Force", self.connectivity)

    def test_connectivity_lockdown_has_restore_state_and_preserves_driver_files(self):
        self.assertIn("[switch]$Restore", self.connectivity)
        self.assertIn("state.json", self.connectivity)
        self.assertIn("Enable-PnpDevice", self.connectivity)
        self.assertIn("Enable-NetAdapter", self.connectivity)
        self.assertIn("Set-Service", self.connectivity)
        self.assertIn("Driver binaries and DriverStore packages are preserved", self.connectivity)
        self.assertNotIn("pnputil.exe /delete-driver", self.connectivity.lower())
        # Registry values and an atomic-write temp file may be removed; driver
        # binaries, device instances and DriverStore packages must not be deleted.
        self.assertIn("Remove-ItemProperty", self.connectivity)
        self.assertIn("Remove-Item -LiteralPath $tempFile", self.connectivity)
        self.assertNotIn("pnputil.exe /delete-driver", self.connectivity.lower())
        self.assertNotIn("Remove-Item -Recurse", self.connectivity)
    def test_runasti_and_notepad_plus_plus_methods_are_invoked(self):
        self.assertIn('reg.exe import "%RUNASTI_FILE%"', self.bat)
        self.assertIn('call "%NPP_INSTALLER%"', self.bat)

    def test_common_runtime_packages_and_7zip_are_present(self):
        for item in ("2005", "2008", "2010", "2012", "2013", "2015-2026", "DirectX", "ip7z/7zip"):
            self.assertIn(item, self.apps)

    def test_optional_browser_installs_are_not_silently_selected(self):
        self.assertIn("Optional browser installs", self.apps)
        self.assertNotIn("Installing Firefox", self.apps)
        self.assertNotIn("Installing Chrome", self.apps)

    def test_power_plan_asset_is_downloaded_from_canonical_playbook_and_verified_before_use(self):
        self.assertIn("POWERPLAN_GIT_SHA1=5956fa3ec20035ce3e1506f4ba93c86b8942ed7c", self.bat)
        self.assertIn("POWERPLAN_SOURCE_URL=https://raw.githubusercontent.com/flashhez/Vain-Playbook/%PLAYBOOK_COMMIT%/Executables/vain.pow", self.bat)
        self.assertIn('"%POWERPLAN_SOURCE_URL%" -o "%POWERPLAN_STAGE_FILE%"', self.bat)
        self.assertIn('-FilePath "%POWERPLAN_STAGE_FILE%" -ExpectedGitBlobSha1 "%POWERPLAN_GIT_SHA1%"', self.bat)
        self.assertNotIn('"%ASSET_BASE_URL%/vain.pow"', self.bat)
        self.assertIn('move /y "%POWERPLAN_STAGE_FILE%" "%POWERPLAN_FILE%"', self.bat)

    def test_power_plan_integrity_and_import_diagnostics_are_present(self):
        self.assertIn("5956fa3ec20035ce3e1506f4ba93c86b8942ed7c", self.config)
        self.assertIn("function Invoke-VainPowerSchemeImport", self.config)
        self.assertIn("$PowerCfgPath /import $FilePath 2>&1", self.config)
        self.assertNotIn("$PowerCfgPath /import $FilePath $RequestedGuid", self.config)
        self.assertIn("$importExitCode = $LASTEXITCODE", self.config)
        self.assertIn("powercfg /import with OS-generated GUID", self.config)
        self.assertIn("File='{1}'; exists={2}; bytes={3}", self.config)

    def test_power_plan_never_imports_using_the_reserved_legacy_guid(self):
        self.assertIn("$PowerCfgPath /import $FilePath 2>&1", self.config)
        self.assertNotIn("/import $FilePath $RequestedGuid", self.config)
        self.assertNotIn("/import $FilePath $requestedPowerGuid", self.config)
        self.assertIn("Windows-generated scheme GUID", self.config)
        self.assertIn("Windows-generated scheme GUID", self.config)
        self.assertIn("LegacyGuid = $RequestedGuid", self.config)
        self.assertIn("LegacyGuid = $RequestedGuid", self.config)
    def test_power_plan_import_uses_the_actual_new_guid_reported_by_windows(self):
        self.assertIn("function Get-VainPowerSchemeEntries", self.config)
        self.assertIn("function Get-VainPowerSchemeGuids", self.config)
        self.assertIn("$requestedPowerGuid = $powerGuid", self.config)
        self.assertIn("$schemeGuidsBeforeImport = @(Get-VainPowerSchemeGuids -Lines $schemesBeforeImport)", self.config)
        self.assertIn("$createdGuids = @($afterGuids | Where-Object { $ExistingGuids -notcontains $_ })", self.config)
        self.assertIn("if ($createdGuids.Count -ne 1)", self.config)
        self.assertIn("$powerGuid = [string]$importResult.Guid", self.config)
        self.assertIn("Windows-generated scheme GUID", self.config)
        self.assertIn("$PowerCfgPath /import $FilePath 2>&1", self.config)
        self.assertIn("new GUID(s)", self.config)
        self.assertIn("active-vain-guid.txt", self.config)
        self.assertIn("$existingVainCandidates", self.config)
        self.assertIn("[char]0x039B", self.config)
        self.assertIn("/changename $powerGuid 'VAIN Playbook'", self.config)
        self.assertIn("$markerGuid = ([IO.File]::ReadAllText($powerPlanGuidMarker))", self.config)
        self.assertIn("[IO.File]::WriteAllText($markerTemporary,$powerGuid", self.config)

    def test_power_plan_duplicate_candidates_use_provenance_without_unsafe_deletion(self):
        self.assertIn("function Resolve-VainPowerSchemeCandidate", self.config)
        self.assertIn("MarkerGuid", self.config)
        self.assertIn("RequestedGuid", self.config)
        self.assertIn("Preserving ambiguous existing VAIN power schemes", self.config)
        self.assertIn("Unselected candidate GUIDs", self.config)
        self.assertIn("if (-not $hadExistingVainPlan -and $existingVainCandidates.Count -eq 0", self.config)
        self.assertNotIn("Multiple possible existing VAIN power schemes were found; refusing to delete any.", self.config)

    def test_power_plan_duplicate_resolution_prefers_marker_then_legacy_then_unique_name(self):
        self.assertIn("if ($markerMatches.Count -eq 1)", self.config)
        self.assertIn("elseif ($legacyMatches.Count -eq 1)", self.config)
        self.assertIn("elseif ($canonicalMatches.Count -eq 1)", self.config)
        self.assertIn("elseif ($candidateList.Count -eq 1)", self.config)
        self.assertIn("Ambiguous = ($candidateList.Count -gt 1 -and -not $selected)", self.config)

    def test_power_plan_import_prefers_native_guid_when_immediate_list_is_stale(self):
        import_output = "Imported Power Scheme Successfully. GUID: e38432d7-2317-4218-8bd1-c13df3d06007"
        existing_guids = ["abc00000-0000-0000-0000-000000000011"]
        pattern_definition = re.search(r"\$reportedGuidPattern = '([^']+)'", self.config)
        self.assertIsNotNone(pattern_definition)
        match = re.search(pattern_definition.group(1), import_output)
        self.assertIsNotNone(match)
        reported_guid = match.group(1).lower()
        self.assertEqual(reported_guid, "e38432d7-2317-4218-8bd1-c13df3d06007")
        self.assertNotIn(reported_guid, existing_guids)

        self.assertIn("$reportedGuidMatch = [regex]::Match($importText,$reportedGuidPattern)", self.config)
        self.assertIn("if ($reportedGuidMatch.Success)", self.config)
        self.assertIn("$actualGuid = $reportedGuidMatch.Groups[1].Value.ToLowerInvariant()", self.config)
        self.assertIn("$createdGuids = @($actualGuid)", self.config)
        self.assertIn("if ($ExistingGuids -contains $actualGuid)", self.config)
        self.assertIn("emitted no parseable GUID", self.config)

    def test_power_plan_recovery_detects_legacy_vain_scheme_from_read_only_metadata(self):
        self.assertIn("HKLM:\\SYSTEM\\CurrentControlSet\\Control\\Power\\User\\PowerSchemes", self.config)
        self.assertIn("Get-ItemProperty -LiteralPath $schemeMetadataPath -ErrorAction Stop", self.config)
        self.assertIn("(dsc\\.gg/vainn|VAIN\\s+LLC)", self.config)
        self.assertIn("Some OEM schemes do not expose readable description metadata.", self.config)

    def test_power_plan_import_rollback_deletes_only_schemes_created_by_this_run(self):
        self.assertIn("$cleanupGuids = @($createdPowerGuids + $unexpectedCreatedGuids | Sort-Object -Unique)", self.config)
        self.assertIn("foreach ($createdGuid in $cleanupGuids)", self.config)
        self.assertIn("$powerCfgPath /delete $createdGuid", self.config)
        self.assertIn("Invoke-VainPowerSchemeImport -PowerCfgPath $powerCfgPath -FilePath $powerPlanBackup -RequestedGuid $existingVainGuid", self.config)
        self.assertIn("$restoredVainGuid = [string]$restoreResult.Guid", self.config)
        self.assertIn("Restored the previous VAIN power plan under GUID", self.config)
        self.assertNotIn("$powerCfgPath /delete $powerGuid 2>&1 | Out-Null", self.config)
        self.assertIn("$importAttempted = $false", self.config)
        self.assertIn("$importAttempted = $true", self.config)
        self.assertIn("if ($existingVainPlanRemoved -or $importAttempted)", self.config)







    def test_finalizer_stages_and_verifies_the_complete_immutable_asset_manifest(self):
        self.assertIn("ASSET_COMMIT=72cb0d0927a557b06f1f4acb3fa2625727304026", self.bat)
        self.assertIn("ASSET_VERIFY_HELPER_GIT_SHA1=ae2f1a3515fe045cd92c60f77b8a60ea3eff9d2b", self.bat)
        self.assertIn("POWERPLAN_SOURCE_URL=https://raw.githubusercontent.com/flashhez/Vain-Playbook/%PLAYBOOK_COMMIT%/Executables/vain.pow", self.bat)
        self.assertIn("CLEANUP_HELPER_GIT_SHA1=55a0e166fb4e2d46dd53214fe5c12743afb392db", self.bat)
        self.assertIn('"%ASSET_BASE_URL%/Verify-VainAssets.ps1" -o "%ASSET_VERIFY_HELPER_TEMP%"', self.bat)
        self.assertIn('-AssetDirectory "%ASSET_STAGE_DIR%"', self.bat)
        self.assertIn('move /y "%ASSET_STAGE_DIR%\\%%F" "%ASSET_DIR%\\%%F"', self.bat)
        for helper in ("Apply-VainConfiguration.ps1", "Apply-VainGamingProfile.ps1", "Disable-VainConnectivity.ps1", "Install-VainCommonApps.ps1", "Verify-VainPlaybookProfiles.ps1", "Remove-VainSetupArtifacts.ps1"):
            self.assertIn(helper, self.asset_verify)
        for obsolete_pin in ("CONFIG_HELPER_GIT_SHA1=", "GAMING_PROFILE_HELPER_GIT_SHA1=", "PROFILE_VERIFY_HELPER_GIT_SHA1="):
            self.assertNotIn(obsolete_pin, self.bat)

    def test_finalizer_goto_targets_are_defined_once_and_exit_codes_are_explicit(self):
        labels = re.findall(r"(?im)^:([A-Za-z0-9_]+)\s*$", self.bat)
        normalized = [label.lower() for label in labels]
        self.assertEqual(len(normalized), len(set(normalized)))
        gotos = re.findall(r"(?im)^\s*goto\s+:([A-Za-z0-9_]+)", self.bat)
        self.assertTrue(gotos)
        self.assertEqual(set(x.lower() for x in gotos) - set(normalized), set())
        self.assertIn("goto :VAIN_FAIL", self.bat)
        self.assertIn("goto :VAIN_CLEANUP", self.bat)
        self.assertIn("endlocal & exit /b %VAIN_EXIT_CODE%", self.bat)

    def test_registry_association_and_vainviewer_install_failures_are_detected(self):
        self.assertIn("$ErrorActionPreference='Stop'; $root=[Microsoft.Win32.Registry]::ClassesRoot", self.bat)
        self.assertIn("Could not create ClassesRoot registry path", self.bat)
        self.assertIn("$ErrorActionPreference='Stop'; $f=$env:VAIN_VIEWER_TEMP", self.bat)
        self.assertIn("VainViewer was not present at the destination after copy.", self.bat)
        self.assertIn("Could not set optional VAIN OEM metadata value", self.bat)

    def test_uac_wrapper_preserves_child_warning_and_failure_exit_codes(self):
        self.assertIn("exit 255", self.bat)
        self.assertIn("if errorlevel 1 goto :VAIN_REQUEST_ELEVATION", self.bat)
        self.assertIn("goto :VAIN_ADMIN", self.bat)
        self.assertIn(":VAIN_REQUEST_ELEVATION", self.bat)
        self.assertIn('set "VAIN_ELEVATED_EXIT=%ERRORLEVEL%"', self.bat)
        self.assertIn('if "%VAIN_ELEVATED_EXIT%"=="255" goto :VAIN_ELEVATION_CANCELLED', self.bat)
        self.assertIn("exit /b %VAIN_ELEVATED_EXIT%", self.bat)
        elevation = self.bat.split(":VAIN_REQUEST_ELEVATION",1)[1].split(":VAIN_ADMIN",1)[0]
        self.assertNotRegex(elevation, r"(?m)^\s*if .*\($")
        self.assertIn("pause\nendlocal & exit /b %VAIN_EXIT_CODE%", self.bat)

    def test_finalizer_propagates_child_exit_codes_and_cleans_temporary_files(self):
        self.assertIn("goto :VAIN_FAIL", self.bat)
        self.assertIn(":VAIN_CLEANUP", self.bat)
        self.assertIn("if defined ASSET_STAGE_DIR if exist", self.bat)
        self.assertIn("endlocal & exit /b %VAIN_EXIT_CODE%", self.bat)
        self.assertIn('if "%VAIN_WARNINGS%"=="0"', self.bat)
        self.assertIn('set "VAIN_EXIT_CODE=2"', self.bat)
        self.assertIn('set "VAIN_EXIT_CODE=1"', self.bat)

    def test_power_plan_import_normalizes_a_rebuilt_copy_against_local_definitions(self):
        self.assertIn("function Copy-VainPowerPlanRegistryNode", self.config)
        self.assertIn("function Invoke-VainPowerPlanCompatibilityNormalization", self.config)
        self.assertIn("$powerPlanVerifiedFile = $powerPlanImportFile", self.config)
        self.assertIn("[IO.File]::Copy($powerPlanVerifiedFile,$powerPlanImportFile,$false)", self.config)
        self.assertIn("Invoke-VainPowerPlanCompatibilityNormalization -Path $powerPlanImportFile", self.config)
        self.assertIn("SYSTEM\\CurrentControlSet\\Control\\Power\\PowerSettings", self.config)
        self.assertIn("$definitionRoot.OpenSubKey($childName,$false)", self.config)
        self.assertIn("$groupDefinition.OpenSubKey($settingName,$false)", self.config)
        self.assertIn("ACSettingIndex", self.config)
        self.assertIn("DCSettingIndex", self.config)
        self.assertIn("RegistryValueKind]::Binary", self.config)
        self.assertIn("RegistryValueKind]::DWord", self.config)
        self.assertIn("$regExe load", self.config)
        self.assertIn("$regExe save", self.config)
        self.assertIn("$regExe unload", self.config)
        self.assertIn("Sysnative\\reg.exe", self.config)
        self.assertIn("The normalized power-plan hive failed its post-write validation.", self.config)
    def test_power_plan_normalization_never_requests_write_access_to_imported_source_hive(self):
        self.assertIn("$sourceRoot = $baseKey.OpenSubKey($sourceHiveName,$false)", self.config)
        self.assertIn("$destinationRoot = $destinationBaseKey.CreateSubKey($destinationHiveSubKey)", self.config)
        self.assertIn("RegistryHive]::CurrentUser", self.config)
        self.assertIn("$destinationHivePath = 'HKCU\\' + $destinationHiveSubKey", self.config)
        self.assertIn("$regExe save $destinationHivePath $normalizedHiveFile /y", self.config)
        self.assertIn("Copy-VainPowerPlanRegistryNode -Source $sourceSetting -Destination $destinationSetting -IncludeChildren", self.config)
        self.assertNotIn("$baseKey.OpenSubKey($hiveName,$true)", self.config)
        self.assertNotIn("$planRoot.OpenSubKey($groupName,$true)", self.config)
        self.assertNotIn("$groupKey.OpenSubKey($settingName,$true)", self.config)
        self.assertIn("read-only source hive", self.config.lower())

    def test_power_plan_replacement_imports_and_activates_before_deleting_existing_plan(self):
        normalize = self.config.index("Invoke-VainPowerPlanCompatibilityNormalization -Path $powerPlanImportFile")
        export_existing = self.config.index("$powerCfgPath /export $powerPlanBackup $existingVainGuid")
        import_plan = self.config.index("Invoke-VainPowerSchemeImport -PowerCfgPath $powerCfgPath -FilePath $powerPlanImportFile")
        query_plan = self.config.index("$powerCfgPath /query $powerGuid")
        activate_plan = self.config.index("$powerCfgPath /setactive $powerGuid")
        persist_marker = self.config.index("[IO.File]::WriteAllText($markerTemporary,$powerGuid")
        delete_previous = self.config.index("$deleteOutput = @(& $powerCfgPath /delete $existingVainGuid 2>&1)")
        self.assertLess(normalize, export_existing)
        self.assertLess(export_existing, import_plan)
        self.assertLess(import_plan, query_plan)
        self.assertLess(query_plan, activate_plan)
        self.assertLess(activate_plan, persist_marker)
        self.assertLess(persist_marker, delete_previous)
        self.assertNotIn("no other power scheme is available for a safe replacement", self.config)
        self.assertIn("The selected existing VAIN plan disappeared before replacement import", self.config)
        self.assertIn("Verified source copy:", self.config)
        self.assertIn("Import working copy:", self.config)
        self.assertIn("unsupported subgroup(s)", self.config)

    def test_power_plan_failed_import_keeps_original_plan_without_reimporting_backup(self):
        self.assertIn("if ($hadExistingVainPlan -and $backupCreated -and $existingVainPlanRemoved", self.config)
        self.assertIn("The original VAIN plan remains installed until the replacement is verified active.", self.config)

    def test_power_plan_hive_normalization_uses_temporary_hiv_and_preserves_input_on_failure(self):
        self.assertIn("'.hiv'", self.config)
        self.assertIn("[IO.File]::Copy($fullPath,$hiveWorkingFile,$false)", self.config)
        self.assertIn("[IO.File]::Copy($normalizedHiveFile,$fullPath,$true)", self.config)
        self.assertIn("reg.exe save", self.config)
        self.assertIn("if (-not $loaded -and (Test-Path -LiteralPath $hiveWorkingFile -PathType Leaf))", self.config)
        self.assertIn("$loaded = $false", self.config)

    def test_power_plan_normalizer_enumerates_all_supported_subgroups_and_default_settings(self):
        start = self.config.index("function Invoke-VainPowerPlanCompatibilityNormalization")
        end = self.config.index("Write-Host '[VAIN] Applying common VAIN Playbook registry actions", start)
        normalizer = self.config[start:end]
        self.assertIn("$noSubgroupGuid = 'fea3413e-7e05-4911-9a71-700331f1c294'", normalizer)
        self.assertIn("$defaultSettingsRoot = $definitionRoot.OpenSubKey($noSubgroupGuid,$false)", normalizer)
        self.assertIn("$sourceChildNames = @($sourceRoot.GetSubKeyNames())", normalizer)
        self.assertIn("foreach ($childName in $sourceChildNames)", normalizer)
        self.assertIn("$groupDefinition = $definitionRoot.OpenSubKey($childName,$false)", normalizer)
        self.assertIn("if ($retainedSettings -gt $retainedSettingsBeforeGroup)", normalizer)
        self.assertIn("$destinationRoot.DeleteSubKeyTree($childName,$false)", normalizer)
        self.assertIn("$settingDefinition = $groupDefinition.OpenSubKey($settingName,$false)", normalizer)
        self.assertIn("$defaultSettingDefinition = $defaultSettingsRoot.OpenSubKey($childName,$false)", normalizer)
        self.assertNotIn("$groupName.ToLowerInvariant() -notin @(", normalizer)
        self.assertNotIn("FriendlyName", normalizer)

    def test_power_plan_normalizer_marks_zero_compatible_settings_as_unusable(self):
        start = self.config.index("function Invoke-VainPowerPlanCompatibilityNormalization")
        end = self.config.index("Write-Host '[VAIN] Applying common VAIN Playbook registry actions", start)
        normalizer = self.config[start:end]
        self.assertIn("$usableSettingCount = $retainedSettings + $retainedDefaultSettings", normalizer)
        self.assertIn("if ($usableSettingCount -eq 0)", normalizer)
        self.assertIn("Mode = 'NoCompatibleSettings'", normalizer)
        self.assertIn("No supported VAIN power-setting subgroup or direct setting matched the local Windows catalogue.", normalizer)
        self.assertIn("DefinitionsAvailable = $true", normalizer)


    def test_zero_compatible_power_settings_abort_before_native_import_or_scheme_changes(self):
        normalize = self.config.index("Invoke-VainPowerPlanCompatibilityNormalization -Path $powerPlanImportFile")
        refusal = self.config.index("if ($normalization.Mode -eq 'NoCompatibleSettings')", normalize)
        list_schemes = self.config.index("$existingSchemes = @(& $powerCfgPath /list", refusal)
        import_plan = self.config.index("Invoke-VainPowerSchemeImport -PowerCfgPath $powerCfgPath -FilePath $powerPlanImportFile", refusal)
        self.assertLess(refusal, list_schemes)
        self.assertLess(refusal, import_plan)
        self.assertIn("Local Windows PowerSettings catalogue has no compatible VAIN subgroups", self.config)
        self.assertIn("the existing power schemes were left untouched", self.config.lower())

    def test_power_plan_normalization_falls_back_when_system_definitions_are_unavailable(self):
        self.assertIn("$definitionCandidates = @('SYSTEM\\CurrentControlSet\\Control\\Power\\PowerSettings')", self.config)
        self.assertIn("SYSTEM\\ControlSet{0:D3}\\Control\\Power\\PowerSettings", self.config)
        self.assertIn("$normalization.Mode -eq 'SourcePassthrough'", self.config)
        self.assertIn("Mode = 'SourcePassthrough'", self.config)
        self.assertIn("deferring compatibility validation to native powercfg.exe", self.config.lower())
        self.assertIn("$importCopySha256 -ne $verifiedSourceSha256", self.config)
        self.assertIn("The source-preserving VAIN power-plan fallback changed the verified .pow bytes.", self.config)
        self.assertNotIn("throw 'Windows power-setting definitions could not be opened", self.config)

    def test_missing_power_definitions_bypass_registry_rewrite_and_leave_native_validation_in_control(self):
        normalization = self.config.index("function Invoke-VainPowerPlanCompatibilityNormalization")
        passthrough = self.config.index("Mode = 'SourcePassthrough'", normalization)
        source_hive_open = self.config.index("$sourceRoot = $baseKey.OpenSubKey($sourceHiveName,$false)", normalization)
        self.assertLess(passthrough, source_hive_open)
        self.assertIn("$PowerCfgPath /import $FilePath", self.config)
        self.assertIn("$powerCfgPath /query $powerGuid", self.config)
        self.assertIn("$queryGuidCount -lt 2", self.config)

    def test_missing_power_definitions_do_not_mount_the_source_hive(self):
        normalization = self.config.index("function Invoke-VainPowerPlanCompatibilityNormalization")
        passthrough = self.config.index("Mode = 'SourcePassthrough'", normalization)
        source_hive_mount = self.config.index("$regExe load $sourceHivePath", normalization)
        temporary_hive_copy = self.config.index("[IO.File]::Copy($fullPath,$hiveWorkingFile,$false)", normalization)
        self.assertLess(passthrough, source_hive_mount)
        self.assertLess(passthrough, temporary_hive_copy)
        self.assertIn("no temporary hklm registry mount", self.config.lower())

    def test_powercfg_key_deleted_is_not_retried_and_checks_partial_imports(self):
        start = self.config.index("function Invoke-VainPowerSchemeImport")
        end = self.config.index("$powerPlan = Join-Path", start)
        importer = self.config[start:end]
        self.assertIn("$importAttemptCount = 1", importer)
        self.assertIn("0x0*3fa|ERROR_KEY_DELETED|marked for deletion", importer)
        self.assertIn("$partialGuids = @(Get-VainPowerSchemeGuids -Lines $postFailureSchemes |", importer)
        self.assertIn("if ($partialGuids.Count -gt 0)", importer)
        self.assertIn("if ($postFailureListExitCode -ne 0)", importer)
        self.assertIn("skipping automatic retry because a partial import cannot be ruled out", importer.lower())
        self.assertIn("The registry key is already marked for deletion; retrying cannot revive it.", importer)
        self.assertIn("$PowerCfgPath /import $FilePath 2>&1", importer)
        failure_section = importer[:importer.index("$importText = $importOutput -join ' '")]
        self.assertNotIn("$maxImportAttempts = 3", failure_section)
        self.assertNotIn("Start-Sleep -Milliseconds", failure_section)
        self.assertNotIn("$PowerCfgPath /import $FilePath $RequestedGuid", importer)

    def test_powercfg_deleted_key_failure_reports_recovery_without_rewriting_system_keys(self):
        self.assertIn("ERROR_KEY_DELETED (Win32 1018)", self.config)
        self.assertIn("will not recreate or overwrite Windows power-scheme registry keys", self.config)
        self.assertIn("reboot to release outstanding handles", self.config)

    def test_power_plan_import_uses_verified_programdata_copy_and_native_powercfg(self):
        self.assertIn("Is64BitOperatingSystem", self.config)
        self.assertIn("Is64BitProcess", self.config)
        self.assertIn("'Sysnative\\powercfg.exe'", self.config)
        self.assertIn("'Vain\\PowerPlanImports'", self.config)
        self.assertIn("[IO.File]::WriteAllBytes($powerPlanImportFile, $powerPlanBytes)", self.config)
        self.assertIn("$stagedSha1 -ne $expectedPowerPlanGitSha1", self.config)
        self.assertIn("-FilePath $powerPlanImportFile", self.config)
        self.assertIn("File='{1}'; exists={2}; bytes={3}", self.config)


    def test_vain_browser_taskbar_message_is_informational_and_registry_counts_are_separate(self):
        self.assertIn("Groups: setup=20, performance=0, apps=273.", self.config)
        self.assertIn("Optional browser-specific taskbar layouts were not selected", self.config)
        self.assertNotIn("apps=273; browser-specific taskbar layouts omitted", self.config)

    def test_power_plan_failure_returns_nonzero_to_the_batch_launcher(self):
        self.assertIn("$script:PowerPlanFailed = $false", self.config)
        self.assertIn("$script:PowerPlanFailed = $true", self.config)
        self.assertIn("if ($script:PowerPlanFailed)", self.config)
        self.assertIn("exit 1", self.config)

    def test_power_plan_query_verification_is_locale_independent(self):
        self.assertIn("$queryGuidCount -lt 2", self.config)
        self.assertIn("[regex]::Matches($queryText", self.config)
        self.assertNotIn("'Power Setting GUID:'", self.config)

    def test_all_13_official_profiles_are_staged_and_hash_verified(self):
        names = (
            "01-setup.yml", "02-security.yml", "03-apps.yml", "04-debloat.yml",
            "05-services.yml", "06-performance.yml", "07-scheduled-tasks.yml",
            "08-tweaks.yml", "09-privacy.yml", "10-explorer.yml",
            "11-system.yml", "12-finalize.yml", "13-network.yml",
        )
        self.assertIn("PLAYBOOK_COMMIT=df70492bafc522c6adbfa1f077ec2e26d43cb038", self.bat)
        self.assertIn("raw.githubusercontent.com/flashhez/Vain-Playbook/%PLAYBOOK_COMMIT%/Configuration/vain", self.bat)
        self.assertIn('powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%ASSET_STAGE_DIR%\\Verify-VainPlaybookProfiles.ps1"', self.bat)
        for name in names:
            self.assertIn(name, self.bat)
            self.assertIn(name, self.profile_verify)
        self.assertIn("Verified all {0} VAIN Playbook profiles", self.profile_verify)
        self.assertIn("[Security.Cryptography.SHA1]::Create()", self.profile_verify)
        self.assertIn("blob {0}", self.profile_verify)

    def test_power_plan_import_exports_existing_plan_and_preserves_other_schemes(self):
        self.assertIn("/export $powerPlanBackup $existingVainGuid", self.config)
        self.assertIn(r"Vain\PowerPlanBackups", self.config)
        self.assertIn("/query $powerGuid", self.config)
        self.assertIn("Existing Balanced, OEM and custom power schemes were preserved.", self.config)
        self.assertIn("The original VAIN plan remains installed until the replacement is verified active.", self.config)
        self.assertIn("Restored the previous VAIN power plan under GUID", self.config)
        self.assertNotIn("if ($schemeGuid -ne $powerGuid) { & powercfg.exe /delete $schemeGuid", self.config)

    def test_winrt_lock_screen_selects_single_argument_astask_overloads(self):
        self.assertIn("$_.GetParameters().Count -eq 1", self.config)
        self.assertIn("IAsyncOperation`1", self.config)
        self.assertIn("$storageArguments = [object[]]::new(1)", self.config)
        self.assertIn("$actionArguments = [object[]]::new(1)", self.config)

    def test_start_menu_cleanup_is_recursive_and_noninteractive(self):
        self.assertIn("$ConfirmPreference = 'None'", self.config)
        self.assertIn("-Recurse -Force -Confirm:$false", self.config)
        self.assertIn("Remove-ItemProperty", self.config)

    def test_mobsync_is_outside_the_current_configuration_scope(self):
        # The current safe conversion does not take ownership of or rewrite
        # MobSync ACLs. It avoids changing a protected system file on systems
        # where no prior ACL snapshot exists.
        self.assertNotIn("MobSync", self.config)
        self.assertNotIn("takeown.exe", self.config)
        self.assertNotIn("Everyone:F", self.config)
        self.assertNotIn("S-1-1-0:F", self.config)
    def test_driver_motw_is_not_removed_and_compactos_is_enabled(self):
        # The configuration conversion does not unblock downloaded binaries or
        # turn off driver signature enforcement. CompactOS remains a separate
        # supported optimization.
        self.assertNotIn("Zone.Identifier", self.config)
        self.assertNotIn("Unblock-File", self.config)
        self.assertIn("$compactExe /CompactOS:always", self.config)
        self.assertNotIn("bcdedit.exe /set testsigning on", self.config.lower())
        self.assertNotIn("nointegritychecks on", self.config.lower())
    def test_peripheral_lockdown_targets_sd_printers_thunderbolt_microphones_and_cameras(self):
        for token in ("SDHost", "Card Reader", "Secure Digital", "PrintQueue", "Printer", "Thunderbolt", "USB4", "Microphone", "Webcam", "Camera"):
            self.assertIn(token, self.connectivity)
        for category in ("SD / Memory Card Reader", "Printer / Print Queue", "Thunderbolt / USB4", "Microphone / Capture Endpoint", "$category = 'Camera'"):
            self.assertIn(category, self.connectivity)

    def test_peripheral_lockdown_disables_print_fax_and_camera_services(self):
        for service in ("Spooler", "Fax", "PrintNotify", "PrintWorkflowUserSvc", "FrameServer", "FrameServerMonitor"):
            self.assertIn(service, self.connectivity)

    def test_peripheral_lockdown_includes_per_user_print_workflow_services(self):
        self.assertIn("PrintWorkflowUserSvc_*", self.connectivity)
        self.assertIn("Spooler", self.connectivity)
        self.assertIn("Fax", self.connectivity)

    def test_peripheral_lockdown_preserves_usb_audio_and_driver_packages(self):
        self.assertIn("Avoid generic USB, storage-controller, audio-controller and speaker matches", self.connectivity)
        self.assertIn("speaker", self.connectivity.lower())
        self.assertIn("core audio/storage/USB devices remain enabled", self.connectivity)
        self.assertIn("DriverStore packages are preserved", self.connectivity)
        self.assertNotIn("Audiosrv", self.connectivity)
        self.assertNotIn("USB Root Hub", self.connectivity)
    def test_optional_peripheral_lockdown_includes_smart_cards_rdp_vm_integration_and_display_audio(self):
        for token in ("SmartCardReader", "Smart Card", "Intel.*Display Audio", "Remote Desktop", "RemoteFX", "Hyper-V.*(Integration", r"\bBTH"):
            self.assertIn(token, self.connectivity)
        for category in ("Smart Card Reader", "Remote Desktop / RDP", "Hyper-V Integration", "Intel Display Audio"):
            self.assertIn(category, self.connectivity)
    def test_optional_service_lockdown_includes_smart_card_rdp_and_all_vmic_services(self):
        for service in ("SCardSvr", "ScDeviceEnum", "SCPolicySvc", "TermService", "SessionEnv", "UmRdpService"):
            self.assertIn(service, self.connectivity)
        self.assertIn("$isVmicService", self.connectivity)

    def test_critical_kernel_drivers_and_windows_security_remain_enabled(self):
        for driver in ("acpipagr", "acpidev", "acpipmi", "acpitime", "acpiex", "wmiacpi", "mmcss", "dptf_acp", "dptf_cpu", "esif_if", "heci", "cmbatt", "battc", "ucmucsiacpiclient", "compositebus", "umbus", "vid"):
            self.assertIn(driver, self.connectivity.lower())
        self.assertIn("Preserving platform-critical kernel drivers", self.connectivity)
        self.assertIn("NDIS virtual/network infrastructure", self.connectivity)
        self.assertIn("Windows Defender Firewall", self.connectivity)
        self.assertNotIn("Set-NetFirewallProfile -Profile Domain,Public,Private -Enabled $false", self.connectivity)
        self.assertNotIn("Set-Service -Name 'MpsSvc'", self.connectivity)
    def test_network_policy_uses_dhcp_adguard_dns_disables_netbios_and_restores_state(self):
        for token in ("94.140.14.14", "94.140.14.15", "Method 'EnableDHCP'", "SetDNSServerSearchOrder", "TcpipNetbiosOptions = [uint32]2", "RegisterThisConnectionsAddress $true", "UseSuffixWhenRegistering $true"):
            self.assertIn(token, self.connectivity)
        self.assertIn("NetworkAdapters", self.connectivity)
        self.assertIn("SetTcpipNetbios", self.connectivity)

    def test_connectivity_registry_snapshot_does_not_hide_access_errors(self):
        start = self.connectivity.index("function Get-VainRegistryValueSnapshot")
        end = self.connectivity.index("function Set-VainRegistryValueFromSnapshot", start)
        snapshot = self.connectivity[start:end]
        self.assertIn("CategoryInfo.Category -eq 'ObjectNotFound'", snapshot)
        self.assertIn("throw (", snapshot)
        self.assertNotIn("catch {}", snapshot)

    def test_connectivity_registry_restore_verifies_data_and_removes_only_new_empty_keys(self):
        self.assertIn("KeyExists=$false", self.connectivity)
        self.assertIn("KeyExists=$true", self.connectivity)
        self.assertIn("Registry restore data verification failed", self.connectivity)
        self.assertIn("Registry restore removal verification failed", self.connectivity)
        self.assertIn("$key.GetSubKeyNames()", self.connectivity)
        self.assertIn("originalKeyExisted", self.connectivity)
        self.assertIn("legacySnapshot", self.connectivity)
        self.assertIn("Remove-Item -LiteralPath $Snapshot.Path -Force", self.connectivity)

    def test_connectivity_restore_keeps_snapshot_when_any_restore_action_fails(self):
        restore = self.connectivity.index("if ($Restore)")
        archive = self.connectivity.index("Connectivity restore completed. Original state archived", restore)
        failure = self.connectivity.index("Connectivity restore had", restore)
        self.assertLess(archive, failure)
        self.assertIn("if ($restoreFailures -eq 0)", self.connectivity[restore:failure])
        self.assertIn("original state file was retained for another restore attempt", self.connectivity)

    def test_connectivity_state_directory_is_acl_protected_and_reparse_points_are_rejected(self):
        self.assertIn("function Protect-VainConnectivityStateDirectory", self.connectivity)
        self.assertIn("FileAttributes]::ReparsePoint", self.connectivity)
        self.assertIn("SetAccessRuleProtection($true,$false)", self.connectivity)
        self.assertIn("S-1-5-32-544", self.connectivity)
        self.assertIn("S-1-5-18", self.connectivity)
        self.assertIn("$script:StateDirectoryProtected = $true", self.connectivity)
        self.assertIn("refusing to trust it", self.connectivity)

    def test_sleep_and_hibernation_disablement_is_state_backed_and_reversible(self):
        for token in ("powercfg.exe /hibernate off", "SUB_SLEEP", "STANDBYIDLE", "PowerSettings", "powercfg.exe /hibernate on"):
            self.assertIn(token, self.connectivity)

    def test_network_snapshot_is_persisted_before_network_and_device_changes(self):
        self.assertLess(self.connectivity.index("Save-VainConnectivityState -State $state"), self.connectivity.index("Set-DnsClientServerAddress"))
        self.assertLess(self.connectivity.index("Save-VainConnectivityState -State $state"), self.connectivity.index("Disable-PnpDevice -InstanceId $device.InstanceId"))

    def test_connectivity_restore_captures_all_peripheral_devices(self):
        self.assertIn("Get-PnpDevice -ErrorAction SilentlyContinue", self.connectivity)
        self.assertIn("Category = $category", self.connectivity)
        self.assertIn("Enable-PnpDevice -InstanceId", self.connectivity)

    def test_smart_card_rdp_vmic_and_intel_display_audio_are_targeted_by_instance(self):
        for token in ("SmartCardReader", "Smart Card Reader", "RDPBUS", "Remote Desktop / RDP", "Hyper-V Integration", "Intel Display Audio", r"\bBTH"):
            self.assertIn(token, self.connectivity)
        for service in ("SCardSvr", "ScDeviceEnum", "SCPolicySvc", "TermService", "SessionEnv", "UmRdpService", "vmic"):
            self.assertIn(service, self.connectivity)

    def test_critical_platform_kernel_drivers_and_security_stack_are_preserved(self):
        for driver in ("acpipagr", "acpidev", "acpipmi", "acpitime", "acpiex", "wmiacpi", "dptf_acp", "dptf_cpu", "esif_if", "intelpmax", "heci", "battc", "cmbatt", "ucmucsiacpiclient", "mmcss", "compositebus", "umbus", "vid", "ndis"):
            self.assertIn(driver, self.connectivity.lower())
        self.assertIn("Preserving platform-critical kernel drivers", self.connectivity)
        self.assertNotIn("Set-NetFirewallProfile -Profile Domain,Public,Private -Enabled $false", self.connectivity)
        self.assertNotIn("Set-Service -Name 'MpsSvc'", self.connectivity)

    def test_ipv6_lockdown_uses_documented_machine_policy_and_snapshots_every_value(self):
        # Maximum documented DisabledComponents mask is 0xFF (255), not 0xFFFFFFFF.
        self.assertIn("DisabledComponents", self.connectivity)
        self.assertIn("Value=255", self.connectivity)
        self.assertIn("Type='DWord'", self.connectivity)
        for policy in ("6to4_State", "ISATAP_State", "Teredo_State", "IPHTTPS_ClientState"):
            self.assertIn(policy, self.connectivity)
        self.assertIn("PropertyType $change.Type", self.connectivity)
        self.assertIn("IPv6 policy read-back verification", self.connectivity)
        self.assertIn("Save-VainConnectivityState -State $state", self.connectivity)

    def test_ipv6_lockdown_does_not_disable_mandatory_tcpip6_driver_or_shared_services(self):
        # Windows does not support completely removing the IPv6 stack; preserve the
        # TCP/IP kernel driver, IP Helper, DHCP/DNS, NDIS and firewall infrastructure.
        for critical in ("Tcpip6.sys", "iphlpsvc", "NDIS", "Base Filtering Engine"):
            self.assertIn(critical.lower(), self.connectivity.lower())
        for unsafe in (
            "Set-Service -Name 'Tcpip6'",
            "Set-Service -Name 'iphlpsvc'",
            "Disable-NetAdapterBinding",
            "sc.exe config tcpip6",
            "sc.exe delete tcpip6",
        ):
            self.assertNotIn(unsafe.lower(), self.connectivity.lower())
        self.assertIn("IPv6 remains required internally by Windows", self.connectivity)

    def test_network_policy_uses_dhcp_dns_netbios_and_saved_restore_state(self):
        for token in ("94.140.14.14", "94.140.14.15", "Method 'EnableDHCP'", "SetDNSServerSearchOrder", "TcpipNetbiosOptions = [uint32]2", "RegisterThisConnectionsAddress $true", "UseSuffixWhenRegistering $true"):
            self.assertIn(token, self.connectivity)
        self.assertIn("NetworkAdapters", self.connectivity)
        self.assertIn("Method 'SetTcpipNetbios'", self.connectivity)
        self.assertIn("Method 'EnableStatic'", self.connectivity)

    def test_sleep_hibernation_privacy_and_explorer_changes_have_restore_snapshots(self):
        for token in ("powercfg.exe /hibernate off", "powercfg.exe /hibernate on", "STANDBYIDLE", "PowerSettings", "AllowTelemetry", "VisualFXSetting", "MinAnimate"):
            self.assertIn(token, self.connectivity)
        self.assertIn("Set-VainRegistryValueFromSnapshot", self.connectivity)

    def test_reruns_preserve_the_first_network_snapshot(self):
        self.assertIn("$knownNetworkIndices = @{}", self.connectivity)
        self.assertIn("if ($knownNetworkIndices.ContainsKey([string]$index)) { continue }", self.connectivity)
        self.assertIn("$knownNetworkIndices[[string]$index] = $true", self.connectivity)

    def test_warning_counter_is_initialized_before_policy_application(self):
        policy = self.connectivity.index("$registryChanges = @(")
        counter = self.connectivity.index("$failures = 0")
        self.assertLess(counter, policy)

    def test_nic_power_saving_is_disabled_with_supported_cmdlets_and_restored(self):
        for token in ("Get-NetAdapterPowerManagement", "Disable-NetAdapterPowerManagement", "-DeviceSleepOnDisconnect", "-SelectiveSuspend", "-D0PacketCoalescing", "Set-NetAdapterPowerManagement", "Set-NetAdapterRss"):
            self.assertIn(token, self.connectivity)
        self.assertIn("RssEnabled", self.connectivity)

    def test_energy_estimation_telemetry_is_snapshotted_and_disabled(self):
        self.assertIn("EnergyEstimationEnabled", self.connectivity)
        self.assertIn("Value=0;Type='DWord'", self.connectivity)

    def test_active_physical_ethernet_snapshot_precedes_configuration_changes(self):
        self.assertLess(self.connectivity.index("Save-VainConnectivityState -State $state"), self.connectivity.index("Set-DnsClientServerAddress"))
        self.assertLess(self.connectivity.index("Save-VainConnectivityState -State $state"), self.connectivity.index("Disable-PnpDevice -InstanceId $device.InstanceId"))


    def _gaming_json_block(self, variable="RegistryChangesJson"):
        pattern = r"\$" + re.escape(variable) + r"\s*=\s*@'\r?\n(.*?)\r?\n'@"
        match = re.search(pattern, self.gaming, re.S)
        self.assertIsNotNone(match, f"Missing {variable} JSON block")
        return json.loads(match.group(1))

    def test_user_reported_vain_guid_is_an_explicit_resolver_candidate(self):
        self.assertIn("e38432d7-2317-4218-8bd1-c13df3d06007", self.config)
        self.assertIn("[string[]]$KnownGuids = @()", self.config)
        self.assertIn("explicitly identified prior VAIN scheme GUID", self.config)
        self.assertIn("-KnownGuids $knownVainGuids", self.config)

    def test_kernel_tuning_preserves_kernel_policy_and_avoids_private_memory_writes(self):
        for token in ("No processor power", "No BCD timer settings", "No private kernel symbols", "static interrupt-affinity masks are written"):
            self.assertIn(token, self.gaming)
        for token in ("Set-Bcd", "Disable-WindowsOptionalFeature", "Set-NetAdapterAdvancedProperty", "NtSetSystemInformation"):
            self.assertNotIn(token, self.gaming)
        self.assertNotIn("MSPower_DeviceEnable", self.config)
        self.assertNotIn("DisableInboxPepGeneratedConstraints", self.config)
        self.assertNotIn("DisableNDISWatchDog", self.config)
        self.assertNotIn("ForceBugcheckForDpcWatchdog", self.config)
    def test_cpu_power_boost_epp_and_core_parking_preserve_existing_plan_values(self):
        self.assertIn("No processor power", self.gaming)
        self.assertIn("boost", self.gaming.lower())
        self.assertIn("core-parking", self.gaming.lower())
        for token in ("/setacvalueindex", "/setdcvalueindex", "ACSettingIndex", "DCSettingIndex", "0cc5b647-c1df-4637-891a-dec35c318583"):
            self.assertNotIn(token, self.gaming)
        self.assertNotIn("HwSchMode", self.gaming)
        self.assertNotIn("EnableVirtualizationBasedSecurity", self.gaming)
    def test_thread_director_uses_upstream_game_and_background_rules_and_playbook_hotkey(self):
        values = self._gaming_json_block()
        rules = [x for x in values if x["Path"].lower().startswith(r"hkcu\software\vaingovernor\profiles\1\rules")]
        games = [x for x in rules if x["Name"] == "ThreadDirector" and int(x["Data"]) == 1]
        background = [x for x in rules if x["Name"] == "ThreadDirector" and int(x["Data"]) == 3]
        self.assertEqual(len(games), 34)
        self.assertEqual(len(background), 17)
        self.assertIn("Ensure-RegKey 'HKCU\\Software\\VainGovernor\\ThreadDirector'", self.gaming)
        self.assertIn("Registry kind read-back mismatch", self.gaming)
        self.assertIn("Registry value read-back did not match", self.gaming)
        self.assertIn("ToUInt32([long]$Data)", self.gaming)
        self.assertIn("ToUInt32([long]$entry.Data)", self.gaming)
        self.assertIn("2147483648", self.gaming)
        self.assertIn('"HotkeyVk","Kind":"DWord","Data":83', self.gaming)
        self.assertIn('"HotkeyMods","Kind":"DWord","Data":12', self.gaming)
        self.assertIn("PrintScreenKeyForSnippingEnabled", self.gaming)
    def test_gaming_profile_registry_paths_are_created_by_registry_provider_before_write_open(self):
        self.assertIn("function Get-RegProviderPath", self.gaming)
        self.assertIn("function Ensure-RegKey", self.gaming)
        self.assertIn("New-Item -Path $providerPath -Force -ErrorAction Stop", self.gaming)
        self.assertIn("$base.OpenSubKey($p.SubKey,$true)", self.gaming)
        self.assertNotIn("$base.CreateSubKey($p.SubKey)", self.gaming)
        self.assertIn("Ensure-RegKey $Path", self.gaming)

    def test_gaming_profile_state_metadata_supports_new_and_legacy_state_objects(self):
        self.assertIn("function Set-StateProperty", self.gaming)
        self.assertIn("AppliedAt=$null", self.gaming)
        self.assertIn("Warnings=0", self.gaming)
        self.assertIn("Set-StateProperty -State $state -Name 'AppliedAt'", self.gaming)
        self.assertIn("Set-StateProperty -State $state -Name 'Warnings'", self.gaming)
        self.assertNotIn("$state.AppliedAt=", self.gaming)
        self.assertNotIn("$state.Warnings=", self.gaming)

    def test_hyperv_vbs_credential_guard_and_security_settings_are_preserved(self):
        for token in ("Set-Bcd", "Disable-WindowsOptionalFeature", "hypervisorlaunchtype", "vsmlaunchtype", "DeviceGuard", "CredentialGuard", "LsaCfgFlags"):
            self.assertNotIn(token, self.gaming)
        self.assertIn("Hyper-V/VBS", self.gaming)
    def test_animation_and_snap_preferences_are_reversible_without_dwm_kernel_overrides(self):
        for token in ("DisallowAnimations", "TurnOffSPIAnimations", "EnableFirstLogonAnimation", "MinAnimate", "UserPreferencesMask", "EnableAeroPeek", "WindowArrangementActive", "SnapAssist", "EnableSnapAssistFlyout", "EnableSnapBar", "EnableTaskGroups", "DisallowShaking"):
            self.assertIn(token, self.gaming)
        self.assertNotIn("OverlayTestMode", self.gaming)
        self.assertNotIn("DisableIndependentFlip", self.gaming)
        self.assertNotIn("DisableProjectedShadowsRendering", self.gaming)
    def test_game_mode_is_enabled_while_hags_fso_heap_and_scaling_are_preserved(self):
        self.assertIn('"AutoGameModeEnabled","Kind":"DWord","Data":1', self.gaming)
        self.assertIn('"AllowAutoGameMode","Kind":"DWord","Data":1', self.gaming)
        for token in ("HwSchMode", "GameDVR_FSEBehavior", "GameDVR_FSEBehaviorMode", "Segment Heap", "DpiValue", "Fullscreen Optimizations"):
            self.assertNotIn(token, self.gaming)
    def test_search_accessibility_notifications_and_security_services_are_preserved(self):
        for token in ("WSearch", "StickyKeys", "Keyboard Response", "ToggleKeys", "MouseKeys", "ColorFiltering", "AccessibilityMonoMixState", "ToastEnabled", "DisableSearch", "Set-Service"):
            self.assertNotIn(token, self.gaming)
    def test_network_driver_settings_and_irq_affinity_are_not_changed_by_gaming_profile(self):
        for token in ("Set-NetAdapterRss", "Set-NetAdapterAdvancedProperty", "*InterruptModeration", "AssignmentSetOverride", "SetValue('DevicePolicy'"):
            self.assertNotIn(token, self.gaming)
    def test_all_vain_package_downloads_and_installers_use_silent_execution(self):
        for token in ("$ProgressPreference = 'SilentlyContinue'", "-WindowStyle Hidden", "'/silent'"):
            self.assertIn(token, self.apps)
        self.assertIn('call "%NPP_INSTALLER%" /silent', self.bat)
        self.assertIn("param([switch]$Restore,[switch]$Silent)", self.npp)
        self.assertIn("if (-not $Silent)", self.npp)
        self.assertIn("Invoke-WebRequest", self.npp)
        self.assertIn("ProgressPreference = 'SilentlyContinue'", self.npp)

    def test_readme_documents_canonical_vain_oled_selectors_and_noverse_decisions(self):
        self.assertIn("VainTools\\Theme\\Palette=0", self.readme)
        self.assertIn("VainGovernor\\Settings\\Theme=0", self.readme)
        self.assertIn("docs/VAIN-Noverse-Win-Config.md", self.readme)
        self.assertIn("VAIN Playbook", self.readme)

    def test_vain_tools_registry_settings_match_the_pinned_playbook(self):
        values = self._gaming_json_block()
        by_key = {
            (entry["Path"].lower(), entry["Name"].lower()): entry["Data"]
            for entry in values
        }
        expected = {
            (r"hkcu\software\vaintools\screenshots", "hotkeyvk"): 83,
            (r"hkcu\software\vaintools\screenshots", "hotkeymods"): 12,
            (r"hkcu\software\vaingovernor", "selectedprofile"): 1,
            (r"hkcu\software\vaintoolbox", "theme"): 2,
        }
        for key, value in expected.items():
            self.assertEqual(by_key.get(key), value, f"Playbook setting mismatch: {key}")

    def test_vain_oled_palette_uses_exact_pinned_playbook_selectors(self):
        self.assertRegex(self.gaming, r'"Path":"HKCU\\\\Software\\\\VainTools\\\\Theme","Name":"Palette","Kind":"DWord","Data":0')
        self.assertRegex(self.gaming, r'"Path":"HKCU\\\\Software\\\\VainGovernor\\\\Settings","Name":"Theme","Kind":"DWord","Data":0')

    def test_vain_timer_task_repairs_existing_folder_and_verifies_highest_runlevel(self):
        for token in ("$folderPath=$TaskPath.TrimEnd", "$root.CreateFolder('VAIN',$null)",
                      "$service.GetFolder($folderPath)", "RunLevel Highest",
                      "timerRegistered.Principal.RunLevel", "memRegistered.Principal.RunLevel",
                      "timerRegistered.Actions[0].Arguments", "memRegistered.Actions[0].Arguments",
                      "TaskRegistrationFailed"):
            self.assertIn(token, self.gaming)

    def test_registry_setvalue_has_provider_fallback_and_critical_rule_failures_stop(self):
        for token in ("New-ItemProperty -LiteralPath", "$script:RegistryProviderFallbacks++",
                      "Registry provider fallback also failed", "$script:CriticalRegistryFailures++",
                      "Vain Governor per-process rule values failed"):
            self.assertIn(token, self.gaming)

    def test_no_vain_v14_power_plan_is_downloaded_or_installed_as_canonical(self):
        self.assertIn("Vain-Playbook/%PLAYBOOK_COMMIT%/Executables/vain.pow", self.bat)
        self.assertIn("/changename $powerGuid 'VAIN Playbook'", self.config)
        self.assertIn("legacy VAIN V14 display name", self.config)

    def test_dynamic_timer_resolution_is_calibrated_and_foreground_game_ac_gated(self):
        for token in ("ZwQueryTimerResolution", "ZwSetTimerResolution", "GetForegroundWindow", "GetSystemPowerStatus", "Sleep(1)", "timer-calibration.json", "timer-calibration.csv", "Get-TimerIdentity", "CalibrateOnly", "WaitOne(500)", "Wait-VainAcPower"):
            self.assertIn(token, self.timer)
        self.assertIn("Invoke-VainDynamicTimerResolution.ps1", self.gaming)
        self.assertIn("GlobalTimerResolutionRequests", self.gaming)
        self.assertIn("$isAc -and $foregroundGame", self.timer)
        self.assertIn("Wait-VainAcPower", self.timer)
        self.assertIn("Watcher received stop during calibration", self.timer)
        self.assertIn("Minimum+1000", self.timer)
        self.assertNotIn("--res 5000", self.gaming)
        self.assertNotIn("ZwTimerResolution.exe", self.gaming)
    def test_memdrain_task_is_manual_only_and_combines_memory_without_standby_purge(self):
        for token in ("NtSetSystemInformation(130", "SeProfileSingleProcessPrivilege", "PagesCombined", "NTSTATUS", "MEMORY_COMBINE_INFORMATION_EX"):
            self.assertIn(token, self.memdrain)
        self.assertIn("VAIN MemDrain Manual (Combine Memory)", self.gaming)
        self.assertIn("manual-only", self.gaming)
        self.assertIn("$memAction=New-ScheduledTaskAction", self.gaming)
        self.assertNotIn("MemoryPurgeStandbyList", self.memdrain)
        self.assertNotIn("MemoryEmptyWorkingSets", self.memdrain)
        self.assertNotIn("MemoryFlushModifiedList", self.memdrain)
    def test_profile_tasks_run_hidden_at_highest_privilege_and_have_restore_snapshots(self):
        for token in (
            "New-ScheduledTaskPrincipal", "-RunLevel Highest", "-LogonType Interactive",
            "New-ScheduledTaskSettingsSet", "-Hidden", "-WindowStyle Hidden",
            "Register-ScheduledTask", "AtLogOn", "TaskSnapshots",
            "Stop-VainTasks", "Restore-VainTasks", "[switch]$Restore",
        ):
            self.assertIn(token, self.gaming)
        mem_action = self.gaming.index("$memAction=New-ScheduledTaskAction")
        mem_register = self.gaming.index("Register-ScheduledTask -TaskName $MemTask", mem_action)
        self.assertNotIn("New-ScheduledTaskTrigger", self.gaming[mem_action:mem_register])

    def test_gaming_profile_rolls_back_registry_values_and_prior_scheduled_tasks(self):
        for token in ("state.json", "RegistrySnapshots", "TaskSnapshots", "Restore-RegSnapshot", "Restore-VainTasks", "RestoredAt"):
            self.assertIn(token, self.gaming)
        for token in ("BcdSettings", "OptionalFeatures", "NetworkAdapters", "Set-Bcd", "Set-NicGamingLatency"):
            self.assertNotIn(token, self.gaming)

    def test_kernel_symbol_offset_script_reports_build_specific_rvas_without_writes(self):
        for token in ("vertarget", "lmvm nt", "!lmi nt", "? nt", "RVA=", "KeQueryInterruptTimePrecise", "KeQuantumEndTimerIncrement", "const STRUCTURES", "nt!_KTHREAD", "nt!_EPROCESS", 'executeReadOnly("dt "+structure)', "missing"):
            self.assertIn(token, self.kernel_symbols)
        for forbidden in ("patchBatch", "patchFunction", "wrmsr", "eb nt!", "ed nt!", "eq nt!", "ExecuteCommand(\"e"):
            self.assertNotIn(forbidden, self.kernel_symbols)

    def test_timer_calibration_cache_identity_and_recalibration_are_per_build_and_cpu(self):
        for token in ("Build=$build", "UBR=$ubr", "Cpu=$cpu", "Minimum=$Minimum", "Maximum=$Maximum", "RequestedHns", "StdevMs"):
            self.assertIn(token, self.timer)
        self.assertIn("Minimum+1000", self.timer)
        self.assertIn("Another process or platform quantization", self.timer)
        self.assertIn("[switch]$Recalibrate", self.timer)
    def test_pawnio_timer_resolution_is_separate_from_hardware_io_access(self):
        self.assertIn("ZwSetTimerResolution", self.timer)
        self.assertNotIn("msr_write", self.timer)
        self.assertNotIn("PawnIO", self.timer)

if __name__ == "__main__":
    unittest.main()
