import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = ROOT / "android" / "win10-launcher"
MANIFEST = APP / "app" / "src" / "main" / "AndroidManifest.xml"
JAVA = APP / "app" / "src" / "main" / "java" / "com" / "flashhez777" / "win10launcher" / "MainActivity.java"
CATALOG = APP / "app" / "src" / "main" / "java" / "com" / "flashhez777" / "win10launcher" / "LauncherCatalog.java"
ROOT_PROFILE = APP / "app" / "src" / "main" / "java" / "com" / "flashhez777" / "win10launcher" / "RootPerformanceProfile.java"
UNIT_TEST = APP / "app" / "src" / "test" / "java" / "com" / "flashhez777" / "win10launcher" / "LauncherCatalogTest.java"
BUILD = APP / "app" / "build.gradle"
WORKFLOW = ROOT / ".github" / "workflows" / "build-win10-android-launcher.yml"


class Win10AndroidLauncherTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = MANIFEST.read_text(encoding="utf-8") if MANIFEST.exists() else ""
        cls.java = JAVA.read_text(encoding="utf-8") if JAVA.exists() else ""
        cls.catalog = CATALOG.read_text(encoding="utf-8") if CATALOG.exists() else ""
        cls.root_profile = ROOT_PROFILE.read_text(encoding="utf-8") if ROOT_PROFILE.exists() else ""
        cls.unit_test = UNIT_TEST.read_text(encoding="utf-8") if UNIT_TEST.exists() else ""
        cls.build = BUILD.read_text(encoding="utf-8") if BUILD.exists() else ""
        cls.workflow = WORKFLOW.read_text(encoding="utf-8") if WORKFLOW.exists() else ""

    def test_android_home_launcher_manifest_and_wallpaper_permission(self):
        self.assertIn('android.permission.SET_WALLPAPER', self.manifest)
        self.assertIn('android.intent.category.HOME', self.manifest)
        self.assertIn('android.intent.category.DEFAULT', self.manifest)
        self.assertIn('android:exported="true"', self.manifest)
        self.assertIn('com.flashhez777.win10launcher', self.build)

    def test_launcher_lists_installed_apps_and_builds_windows_tiles(self):
        self.assertIn('Intent.CATEGORY_LAUNCHER', self.java)
        self.assertIn('queryIntentActivities', self.java)
        self.assertIn('PINNED APPS', self.java)
        self.assertIn('GridLayout', self.java)
        self.assertIn('WindowsLogoView', self.java)

    def test_automatically_generates_high_resolution_wallpaper(self):
        self.assertIn('metrics.widthPixels * 2', self.java)
        self.assertIn('metrics.heightPixels * 2', self.java)
        self.assertIn('LinearGradient', self.java)
        self.assertIn('createWindowsWallpaper', self.java)

    def test_sets_home_and_lock_wallpaper_with_public_android_api(self):
        self.assertIn('WallpaperManager.getInstance', self.java)
        self.assertIn('manager.setBitmap', self.java)
        self.assertIn('WallpaperManager.FLAG_SYSTEM | WallpaperManager.FLAG_LOCK', self.java)
        self.assertIn('WALLPAPER_APPLIED_HOME_AND_LOCK', self.java)

    def test_backs_up_original_home_wallpaper_and_supports_restore(self):
        self.assertIn('original-system-wallpaper.png', self.java)
        self.assertIn('ORIGINAL_WALLPAPER_BACKED_UP', self.java)
        self.assertIn('RESTORE_WALLPAPER', self.java)
        self.assertIn('ORIGINAL_WALLPAPER_RESTORED_HOME_AND_LOCK', self.java)

    def test_limits_scope_to_normal_launcher_and_wallpaper_permissions(self):
        self.assertIn('android.permission.SET_WALLPAPER', self.manifest)
        self.assertIn('android.permission.READ_EXTERNAL_STORAGE', self.manifest)
        self.assertIn('android.intent.category.LAUNCHER', self.manifest)
        self.assertNotIn('android.permission.MANAGE_EXTERNAL_STORAGE', self.manifest)
        self.assertNotIn('android.permission.WRITE_SETTINGS', self.manifest)
        self.assertNotIn('android.permission.BIND_ACCESSIBILITY_SERVICE', self.manifest)

    def test_targets_android_11_and_builds_signed_debug_apk(self):
        self.assertIn('targetSdk 30', self.build)
        self.assertIn('minSdk 26', self.build)
        self.assertIn('versionCode 2', self.build)
        self.assertIn('applicationIdSuffix ".termux"', self.build)
        self.assertIn('assembleHostDebug', self.workflow)
        self.assertIn('assembleTermuxDebug', self.workflow)
        self.assertIn('apksigner', self.workflow)
        self.assertIn('verify --verbose', self.workflow)

    def test_termux_variant_requests_home_role_and_wallpaper_permission_in_app(self):
        self.assertIn('RoleManager.ROLE_HOME', self.java)
        self.assertIn('createRequestRoleIntent', self.java)
        self.assertIn('REQUEST_HOME_ROLE', self.java)
        self.assertIn('requestPermissions(', self.java)
        self.assertIn('REQUEST_WALLPAPER_READ_PERMISSION', self.java)
        self.assertIn('ORIGINAL_WALLPAPER_BACKUP_SKIPPED_PERMISSION', self.java)
        self.assertIn('WALLPAPER_READ_PERMISSION_DENIED_BACKUP_WILL_BE_SKIPPED', self.java)


    def test_launcher_is_reworked_into_start_apps_games_performance_and_settings_pages(self):
        for token in ("PAGE_HOME", "PAGE_APPS", "PAGE_GAMES", "PAGE_PERFORMANCE", "PAGE_SETTINGS", "GAMING HUB", "ALL APPS"):
            self.assertIn(token, self.java)

    def test_game_catalog_supports_android_game_category_manual_pins_search_and_recents(self):
        for token in ("filter", "gamesOnly", "togglePackage", "recent", "CATEGORY_GAME"):
            self.assertIn(token, self.catalog + self.java)
        self.assertIn("LauncherCatalogTest", self.unit_test)

    def test_game_focus_mode_restores_the_original_dnd_filter(self):
        self.assertIn("ACCESS_NOTIFICATION_POLICY", self.manifest)
        for token in ("isNotificationPolicyAccessGranted", "INTERRUPTION_FILTER_PRIORITY", "restoreGamingSession"):
            self.assertIn(token, self.java)

    def test_root_gaming_profile_is_opt_in_and_restores_original_settings(self):
        for token in ("window_animation_scale", "transition_animation_scale", "animator_duration_scale", "background_process_limit"):
            self.assertIn(token, self.root_profile)
        self.assertIn("restore", self.root_profile.lower())
        self.assertIn("su", self.root_profile)

    def test_launcher_does_not_claim_fake_fps_boost_or_kill_background_apps(self):
        forbidden = ("killBackgroundProcesses", "force-stop", "cpufreq", "set_max_freq", "thermal-engine")
        combined = self.java + self.catalog + self.root_profile
        for token in forbidden:
            self.assertNotIn(token, combined)

    def test_build_workflow_publishes_apk_and_sha256_for_host_installers(self):
        self.assertIn('FLASH-Windows10-AndroidLauncher.apk', self.workflow)
        self.assertIn('sha256sum', self.workflow)
        self.assertIn('HOST_TAG="win10-android-launcher-v1"', self.workflow)
        self.assertIn('win10-android-termux-v1', self.workflow)
        self.assertIn('FLASH-Windows10-TermuxLauncher.apk', self.workflow)
        self.assertIn('gh release upload', self.workflow)
        self.assertIn('gh release create', self.workflow)


if __name__ == "__main__":
    unittest.main(verbosity=2)
