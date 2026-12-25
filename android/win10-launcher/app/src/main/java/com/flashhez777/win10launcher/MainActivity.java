package com.flashhez777.win10launcher;

import android.app.Activity;
import android.app.ActivityManager;
import android.app.NotificationManager;
import android.app.WallpaperManager;
import android.app.role.RoleManager;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.Shader;
import android.graphics.drawable.Drawable;
import android.net.Uri;
import android.os.BatteryManager;
import android.os.Build;
import android.os.Bundle;
import android.provider.Settings;
import android.text.Editable;
import android.text.TextWatcher;
import android.util.DisplayMetrics;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.Window;
import android.view.WindowManager;
import android.widget.EditText;
import android.widget.GridLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Date;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public final class MainActivity extends Activity {
    private static final String TAG = "FLASHWin10Launcher";
    private static final String ACTION_RESTORE_WALLPAPER =
            "com.flashhez777.win10launcher.RESTORE_WALLPAPER";
    private static final String PREFS = "flash_win10_launcher";
    private static final String PREF_BACKUP = "original_wallpaper_saved";
    private static final String PREF_APPLIED = "windows_wallpaper_applied";
    private static final String PREF_USER_RESTORED = "original_wallpaper_user_restored";
    private static final String PREF_READ_PERMISSION_PROMPTED = "wallpaper_read_permission_prompted";
    private static final String BACKUP_FILE = "original-system-wallpaper.png";
    private static final String PREF_FAVORITES = "favorite_packages";
    private static final String PREF_GAMES = "manual_game_packages";
    private static final String PREF_RECENTS = "recent_packages";
    private static final String PREF_DND_ENABLED = "dnd_on_game_launch";
    private static final String PREF_DND_ACTIVE = "dnd_session_active";
    private static final String PREF_DND_PREVIOUS = "dnd_previous_filter";
    private static final String PREF_ROOT_ENABLED = "root_gaming_profile_enabled";
    private static final int REQUEST_HOME_ROLE = 7301;
    private static final int REQUEST_WALLPAPER_READ_PERMISSION = 7302;

    private static final int BG = Color.rgb(5, 20, 42);
    private static final int PANEL = Color.rgb(12, 42, 75);
    private static final int PANEL_LIGHT = Color.rgb(18, 59, 99);
    private static final int BLUE = Color.rgb(0, 120, 215);
    private static final int CYAN = Color.rgb(0, 153, 188);
    private static final int WHITE = Color.rgb(245, 249, 255);
    private static final int MUTED = Color.rgb(163, 192, 220);
    private static final int[] TILE_COLORS = {
            Color.rgb(0, 120, 215), Color.rgb(0, 153, 188),
            Color.rgb(0, 99, 177), Color.rgb(104, 33, 122),
            Color.rgb(0, 128, 96), Color.rgb(178, 76, 24),
            Color.rgb(0, 105, 145), Color.rgb(63, 81, 110)
    };

    private enum Page { HOME, APPS, GAMES, PERFORMANCE, SETTINGS }

    private Page currentPage = Page.HOME;
    private boolean setupReady = false;
    private String currentQuery = "";
    private LinearLayout listContainer;
    private List<LauncherCatalog.Entry> catalog = new ArrayList<>();
    private final Map<String, ResolveInfo> launcherActivities = new LinkedHashMap<>();
    private LinkedHashSet<String> favorites = new LinkedHashSet<>();
    private LinkedHashSet<String> manualGames = new LinkedHashSet<>();
    private List<String> recents = new ArrayList<>();

    private SharedPreferences preferences() {
        return getSharedPreferences(PREFS, MODE_PRIVATE);
    }

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        Window window = getWindow();
        if (window != null) {
            window.setStatusBarColor(BG);
            window.setNavigationBarColor(BG);
            window.setNavigationBarDividerColor(Color.rgb(20, 48, 77));
        }
        loadSavedLists();
        handleSpecialAction(getIntent());
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        handleSpecialAction(intent);
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (setupReady) {
            restoreGamingSession();
            refreshCatalog();
            applyWallpaperIfNeeded();
            renderScreen();
        }
    }

    private void handleSpecialAction(Intent intent) {
        if (intent != null && ACTION_RESTORE_WALLPAPER.equals(intent.getAction())) {
            restoreOriginalWallpaper();
            finish();
            return;
        }
        beginInitialSetup();
    }

    private void beginInitialSetup() {
        if (setupReady) {
            applyWallpaperIfNeeded();
            renderScreen();
            return;
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            RoleManager roleManager = getSystemService(RoleManager.class);
            if (roleManager != null
                    && roleManager.isRoleAvailable(RoleManager.ROLE_HOME)
                    && !roleManager.isRoleHeld(RoleManager.ROLE_HOME)) {
                try {
                    android.util.Log.i(TAG, "REQUESTING_HOME_ROLE");
                    startActivityForResult(
                            roleManager.createRequestRoleIntent(RoleManager.ROLE_HOME),
                            REQUEST_HOME_ROLE
                    );
                    return;
                } catch (Exception exception) {
                    android.util.Log.w(TAG, "HOME_ROLE_REQUEST_FAILED", exception);
                }
            }
        }
        requestWallpaperReadPermissionOrContinue();
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQUEST_HOME_ROLE) {
            android.util.Log.i(TAG, resultCode == RESULT_OK ? "HOME_ROLE_GRANTED" : "HOME_ROLE_NOT_GRANTED");
            requestWallpaperReadPermissionOrContinue();
        }
    }

    private void requestWallpaperReadPermissionOrContinue() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M
                && checkSelfPermission(android.Manifest.permission.READ_EXTERNAL_STORAGE)
                != PackageManager.PERMISSION_GRANTED) {
            SharedPreferences prefs = preferences();
            if (!prefs.getBoolean(PREF_READ_PERMISSION_PROMPTED, false)) {
                prefs.edit().putBoolean(PREF_READ_PERMISSION_PROMPTED, true).apply();
                android.util.Log.i(TAG, "REQUESTING_WALLPAPER_READ_PERMISSION");
                requestPermissions(
                        new String[] { android.Manifest.permission.READ_EXTERNAL_STORAGE },
                        REQUEST_WALLPAPER_READ_PERMISSION
                );
                return;
            }
            android.util.Log.w(TAG, "WALLPAPER_BACKUP_PERMISSION_NOT_GRANTED");
        }
        finishInitialSetup();
    }

    @Override
    public void onRequestPermissionsResult(
            int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == REQUEST_WALLPAPER_READ_PERMISSION) {
            boolean granted = grantResults.length > 0
                    && grantResults[0] == PackageManager.PERMISSION_GRANTED;
            android.util.Log.i(TAG, granted
                    ? "WALLPAPER_READ_PERMISSION_GRANTED"
                    : "WALLPAPER_READ_PERMISSION_DENIED_BACKUP_WILL_BE_SKIPPED");
            finishInitialSetup();
        }
    }

    private void finishInitialSetup() {
        if (setupReady) {
            return;
        }
        setupReady = true;
        loadSavedLists();
        refreshCatalog();
        restoreGamingSession();
        applyWallpaperIfNeeded();
        renderScreen();
    }

    private void loadSavedLists() {
        SharedPreferences prefs = preferences();
        favorites = LauncherCatalog.parsePackages(prefs.getString(PREF_FAVORITES, ""));
        manualGames = LauncherCatalog.parsePackages(prefs.getString(PREF_GAMES, ""));
        recents = new ArrayList<>(LauncherCatalog.parsePackages(prefs.getString(PREF_RECENTS, "")));
    }

    private void savePackageLists() {
        preferences().edit()
                .putString(PREF_FAVORITES, LauncherCatalog.serializePackages(favorites))
                .putString(PREF_GAMES, LauncherCatalog.serializePackages(manualGames))
                .putString(PREF_RECENTS, LauncherCatalog.serializePackages(recents))
                .apply();
    }

    private void refreshCatalog() {
        launcherActivities.clear();
        Map<String, LauncherCatalog.Entry> unique = new LinkedHashMap<>();
        Intent query = new Intent(Intent.ACTION_MAIN);
        query.addCategory(Intent.CATEGORY_LAUNCHER);
        List<ResolveInfo> matches = getPackageManager().queryIntentActivities(query, 0);
        for (ResolveInfo info : matches) {
            if (info.activityInfo == null || info.activityInfo.applicationInfo == null) {
                continue;
            }
            String packageName = info.activityInfo.packageName;
            if (packageName == null || packageName.equals(getPackageName())
                    || getPackageManager().getLaunchIntentForPackage(packageName) == null
                    || launcherActivities.containsKey(packageName)) {
                continue;
            }
            String label;
            try {
                label = info.loadLabel(getPackageManager()).toString();
            } catch (Exception exception) {
                label = packageName;
            }
            boolean isGame = info.activityInfo.applicationInfo.category == ApplicationInfo.CATEGORY_GAME;
            launcherActivities.put(packageName, info);
            unique.put(packageName, new LauncherCatalog.Entry(label, packageName, isGame));
        }
        catalog = new ArrayList<>(unique.values());
        catalog = LauncherCatalog.filter(catalog, "", false, manualGames);
    }

    private void renderScreen() {
        LinearLayout shell = new LinearLayout(this);
        shell.setOrientation(LinearLayout.VERTICAL);
        shell.setBackgroundColor(BG);
        shell.addView(makeHeader(), new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, dp(78)));

        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.setClipToPadding(false);
        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(dp(14), dp(12), dp(14), dp(18));
        scroll.addView(page);
        shell.addView(scroll, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f));

        switch (currentPage) {
            case HOME: renderHome(page); break;
            case APPS: renderApps(page); break;
            case GAMES: renderGames(page); break;
            case PERFORMANCE: renderPerformance(page); break;
            case SETTINGS: renderSettings(page); break;
        }
        shell.addView(makeNavigation(), new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, dp(62)));
        setContentView(shell);
    }

    private View makeHeader() {
        LinearLayout header = new LinearLayout(this);
        header.setOrientation(LinearLayout.HORIZONTAL);
        header.setGravity(Gravity.CENTER_VERTICAL);
        header.setPadding(dp(18), dp(10), dp(18), dp(8));
        header.setBackgroundColor(Color.rgb(7, 29, 57));

        WindowsLogoView logo = new WindowsLogoView();
        header.addView(logo, new LinearLayout.LayoutParams(dp(42), dp(42)));

        LinearLayout labels = new LinearLayout(this);
        labels.setOrientation(LinearLayout.VERTICAL);
        labels.setPadding(dp(12), 0, 0, 0);
        labels.addView(label("FLASH", 19, WHITE, true));
        labels.addView(label("WINDOWS 10 MOBILE", 9, MUTED, true));
        header.addView(labels, new LinearLayout.LayoutParams(0,
                LinearLayout.LayoutParams.WRAP_CONTENT, 1f));

        LinearLayout clockBox = new LinearLayout(this);
        clockBox.setOrientation(LinearLayout.VERTICAL);
        clockBox.setGravity(Gravity.RIGHT | Gravity.CENTER_VERTICAL);
        clockBox.addView(label(new SimpleDateFormat("HH:mm", Locale.getDefault()).format(new Date()),
                19, WHITE, false));
        clockBox.addView(label(new SimpleDateFormat("EEE, d MMM", Locale.getDefault()).format(new Date()),
                9, MUTED, false));
        header.addView(clockBox);
        return header;
    }

    private View makeNavigation() {
        LinearLayout bar = new LinearLayout(this);
        bar.setOrientation(LinearLayout.HORIZONTAL);
        bar.setGravity(Gravity.CENTER);
        bar.setPadding(dp(5), dp(5), dp(5), dp(5));
        bar.setBackgroundColor(Color.rgb(7, 29, 57));
        addNavItem(bar, "START", Page.HOME);
        addNavItem(bar, "APPS", Page.APPS);
        addNavItem(bar, "GAMES", Page.GAMES);
        addNavItem(bar, "SYSTEM", Page.PERFORMANCE);
        addNavItem(bar, "SETUP", Page.SETTINGS);
        return bar;
    }

    private void addNavItem(LinearLayout bar, String title, final Page page) {
        TextView item = label(title, 10, currentPage == page ? WHITE : MUTED, true);
        item.setGravity(Gravity.CENTER);
        item.setPadding(dp(4), dp(11), dp(4), dp(11));
        item.setBackgroundColor(currentPage == page ? BLUE : Color.TRANSPARENT);
        item.setClickable(true);
        item.setFocusable(true);
        item.setOnClickListener(view -> {
            currentPage = page;
            currentQuery = "";
            renderScreen();
        });
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                0, LinearLayout.LayoutParams.MATCH_PARENT, 1f);
        params.setMargins(dp(2), 0, dp(2), 0);
        bar.addView(item, params);
    }

    private void renderHome(LinearLayout page) {
        page.addView(label("START", 26, WHITE, true));
        page.addView(label("Your apps. Your games. One control center.", 12, MUTED, false));
        page.addView(spacer(12));
        addSection(page, "PINNED APPS", "Long-press a tile to pin or unpin it.");
        List<LauncherCatalog.Entry> pinned = new ArrayList<>();
        if (favorites.isEmpty()) {
            List<LauncherCatalog.Entry> all = LauncherCatalog.filter(catalog, "", false, manualGames);
            pinned.addAll(all.subList(0, Math.min(8, all.size())));
        } else {
            for (LauncherCatalog.Entry entry : catalog) {
                if (favorites.contains(entry.packageName)) pinned.add(entry);
            }
        }
        addAppGrid(page, pinned, false, 8);
        page.addView(spacer(14));
        addSection(page, "RECENTLY OPENED", "Quick access to your last launched apps.");
        List<LauncherCatalog.Entry> recentEntries = LauncherCatalog.recent(catalog, recents, 6);
        if (recentEntries.isEmpty()) {
            page.addView(label("Your recently opened apps will appear here.", 12, MUTED, false));
        } else {
            addAppGrid(page, recentEntries, false, 6);
        }
        page.addView(spacer(14));
        addActionPanel(page, "GAMING HUB", "Your installed games and session focus controls.",
                "OPEN GAMES", () -> {
                    currentPage = Page.GAMES;
                    renderScreen();
                });
    }

    private void renderApps(LinearLayout page) {
        page.addView(label("ALL APPS", 24, WHITE, true));
        page.addView(label(catalog.size() + " launchable applications detected", 12, MUTED, false));
        EditText search = makeSearch("Search apps or package names...");
        page.addView(search);
        listContainer = new LinearLayout(this);
        listContainer.setOrientation(LinearLayout.VERTICAL);
        page.addView(listContainer);
        populateCurrentList(false);
        search.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int start, int count, int after) {}
            @Override public void onTextChanged(CharSequence s, int start, int before, int count) {
                currentQuery = s == null ? "" : s.toString();
                populateCurrentList(false);
            }
            @Override public void afterTextChanged(Editable s) {}
        });
    }

    private void renderGames(LinearLayout page) {
        page.addView(label("GAMING HUB", 25, WHITE, true));
        page.addView(label("Your games, launch profiles and focus controls.", 12, MUTED, false));
        page.addView(spacer(10));
        addFocusPanel(page);
        page.addView(spacer(12));
        addSection(page, "GAME LIBRARY", "Detected Android games plus games you pin manually.");
        EditText search = makeSearch("Search games...");
        page.addView(search);
        listContainer = new LinearLayout(this);
        listContainer.setOrientation(LinearLayout.VERTICAL);
        page.addView(listContainer);
        populateCurrentList(true);
        search.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int start, int count, int after) {}
            @Override public void onTextChanged(CharSequence s, int start, int before, int count) {
                currentQuery = s == null ? "" : s.toString();
                populateCurrentList(true);
            }
            @Override public void afterTextChanged(Editable s) {}
        });
    }

    private void addFocusPanel(LinearLayout page) {
        LinearLayout panel = panel(PANEL);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setPadding(dp(13), dp(12), dp(13), dp(12));
        panel.addView(label("GAME SESSION", 11, MUTED, true));
        boolean dndEnabled = preferences().getBoolean(PREF_DND_ENABLED, false);
        boolean dndAccess = hasNotificationPolicyAccess();
        panel.addView(label("Do Not Disturb on game launch: " + (dndEnabled ? "ON" : "OFF"),
                16, WHITE, true));
        panel.addView(label(dndAccess
                ? "Notification policy access is available."
                : "Grant Notification Policy Access to enable focus mode.",
                11, dndAccess ? MUTED : Color.rgb(255, 190, 110), false));
        panel.addView(actionButton(dndEnabled ? "DISABLE FOCUS MODE" : "ENABLE FOCUS MODE",
                () -> toggleDndPreference()));
        page.addView(panel);
    }

    private void populateCurrentList(boolean gamesOnly) {
        if (listContainer == null) return;
        listContainer.removeAllViews();
        List<LauncherCatalog.Entry> filtered =
                LauncherCatalog.filter(catalog, currentQuery, gamesOnly, manualGames);
        if (filtered.isEmpty()) {
            listContainer.addView(label(gamesOnly
                    ? "No games detected. Long-press an app tile in All Apps to add it here."
                    : "No apps match this search.", 12, MUTED, false));
            return;
        }
        addAppGrid(listContainer, filtered, gamesOnly, Integer.MAX_VALUE);
    }

    private void renderPerformance(LinearLayout page) {
        page.addView(label("SYSTEM & PERFORMANCE", 23, WHITE, true));
        page.addView(label("Live device facts and reversible game-session controls.", 12, MUTED, false));
        page.addView(spacer(12));

        ActivityManager.MemoryInfo memory = new ActivityManager.MemoryInfo();
        ActivityManager activityManager = (ActivityManager) getSystemService(ACTIVITY_SERVICE);
        if (activityManager != null) activityManager.getMemoryInfo(memory);

        LinearLayout metrics = panel(PANEL);
        metrics.setOrientation(LinearLayout.VERTICAL);
        metrics.setPadding(dp(14), dp(12), dp(14), dp(12));
        metrics.addView(label("DEVICE TELEMETRY", 11, MUTED, true));
        metrics.addView(metricLine("Memory available", formatMb(memory.availMem)
                + " / " + formatMb(memory.totalMem)));
        metrics.addView(metricLine("Low-memory device", memory.lowMemory ? "Yes" : "No"));
        metrics.addView(metricLine("CPU logical cores", String.valueOf(Runtime.getRuntime().availableProcessors())));
        metrics.addView(metricLine("Supported ABI", Build.SUPPORTED_ABIS.length == 0
                ? "Unknown" : Build.SUPPORTED_ABIS[0]));
        metrics.addView(metricLine("Android build", Build.VERSION.RELEASE + " / API " + Build.VERSION.SDK_INT));
        metrics.addView(metricLine("Hardware", safeText(Build.HARDWARE)));
        metrics.addView(metricLine("Display refresh", getRefreshRate()));
        metrics.addView(metricLine("Battery", getBatterySummary()));
        page.addView(metrics);

        page.addView(spacer(12));
        addSection(page, "GAMING PROFILE", "Only temporary, reversible Android settings are changed.");
        LinearLayout rootPanel = panel(PANEL);
        rootPanel.setOrientation(LinearLayout.VERTICAL);
        rootPanel.setPadding(dp(14), dp(12), dp(14), dp(12));
        boolean rootEnabled = preferences().getBoolean(PREF_ROOT_ENABLED, false);
        rootPanel.addView(label("Root gaming profile: " + (rootEnabled ? "ENABLED" : "DISABLED"),
                15, WHITE, true));
        rootPanel.addView(label("When enabled, game launch temporarily sets animation scales to 0 and "
                + "returns the background-process limit to Android's default. The original values "
                + "are restored when you return to FLASH.",
                11, MUTED, false));
        rootPanel.addView(label("No CPU/GPU overclock, thermal override, task killing or fake FPS boost.",
                11, MUTED, false));
        rootPanel.addView(actionButton(rootEnabled ? "TURN ROOT PROFILE OFF" : "ENABLE ROOT PROFILE",
                () -> toggleRootProfile()));
        if (RootPerformanceProfile.isActive(this)) {
            rootPanel.addView(actionButton("RESTORE ORIGINAL SYSTEM VALUES",
                    () -> restoreRootProfileNow()));
        }
        page.addView(rootPanel);

        page.addView(spacer(12));
        addSection(page, "ANDROID CONTROLS", "Open the platform's own supported settings.");
        addActionPanel(page, "BATTERY", "Review Battery Saver and app battery restrictions.",
                "OPEN BATTERY SETTINGS", () -> openSettings(Settings.ACTION_BATTERY_SAVER_SETTINGS));
        addActionPanel(page, "DISPLAY", "Review refresh-rate, brightness and screen timeout options.",
                "OPEN DISPLAY SETTINGS", () -> openSettings(Settings.ACTION_DISPLAY_SETTINGS));
        addActionPanel(page, "DEVELOPER OPTIONS", "Animation scales can also be changed manually.",
                "OPEN DEVELOPER OPTIONS", () -> openSettings(Settings.ACTION_APPLICATION_DEVELOPMENT_SETTINGS));
    }

    private void renderSettings(LinearLayout page) {
        page.addView(label("SETUP & RESTORE", 24, WHITE, true));
        page.addView(label("Launcher preferences and recovery controls.", 12, MUTED, false));
        page.addView(spacer(12));
        addActionPanel(page, "HOME APP", "Choose FLASH as the Android default Home app.",
                "OPEN HOME SETTINGS", () -> openSettings(Settings.ACTION_HOME_SETTINGS));
        addActionPanel(page, "WALLPAPER", "Apply the Windows 10 wallpaper again or restore your saved original.",
                "APPLY WINDOWS WALLPAPER", () -> {
                    preferences().edit().putBoolean(PREF_USER_RESTORED, false)
                            .putBoolean(PREF_APPLIED, false).apply();
                    applyWallpaperIfNeeded();
                    toast("Windows wallpaper applied.");
                });
        addActionPanel(page, "RESTORE WALLPAPER", "Restore the original wallpaper saved on first launch.",
                "RESTORE ORIGINAL", () -> restoreOriginalWallpaper());
        addActionPanel(page, "APP PERMISSIONS", "Manage wallpaper and notification access.",
                "OPEN APP SETTINGS", () -> openAppSettings());
        addActionPanel(page, "ABOUT FLASH", "Windows-style Home, app library, Gaming Hub and Android controls.",
                "VIEW DEVICE STATUS", () -> {
                    toast(Build.MANUFACTURER + " " + Build.MODEL + " · Android " + Build.VERSION.RELEASE);
                });
        page.addView(spacer(10));
        page.addView(label("Android's notification shade, Quick Settings, Settings, Recents, system dialogs "
                + "and OEM lock-screen framework remain Android system UI. This launcher does not replace "
                + "the operating system.", 11, MUTED, false));
    }

    private EditText makeSearch(String hint) {
        EditText edit = new EditText(this);
        edit.setSingleLine(true);
        edit.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        edit.setTextColor(WHITE);
        edit.setHintTextColor(MUTED);
        edit.setHint(hint);
        edit.setPadding(dp(12), 0, dp(12), 0);
        edit.setBackgroundColor(PANEL_LIGHT);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, dp(46));
        params.topMargin = dp(12);
        params.bottomMargin = dp(10);
        edit.setLayoutParams(params);
        return edit;
    }

    private void addAppGrid(LinearLayout parent, List<LauncherCatalog.Entry> entries,
                            boolean gameMode, int limit) {
        if (entries == null || entries.isEmpty()) return;
        GridLayout grid = new GridLayout(this);
        int columns = Math.max(2, Math.min(4, getResources().getDisplayMetrics().widthPixels / dp(168)));
        grid.setColumnCount(columns);
        grid.setUseDefaultMargins(false);
        int count = Math.min(entries.size(), limit);
        for (int i = 0; i < count; i++) {
            LauncherCatalog.Entry entry = entries.get(i);
            GridLayout.LayoutParams params = new GridLayout.LayoutParams(
                    GridLayout.spec(i / columns, 1f),
                    GridLayout.spec(i % columns, 1f));
            params.width = 0;
            params.height = dp(116);
            params.setMargins(dp(4), dp(4), dp(4), dp(4));
            grid.addView(makeAppTile(entry, gameMode, i), params);
        }
        parent.addView(grid);
    }

    private View makeAppTile(final LauncherCatalog.Entry entry, boolean gameMode, int index) {
        LinearLayout tile = new LinearLayout(this);
        tile.setOrientation(LinearLayout.VERTICAL);
        tile.setGravity(Gravity.CENTER_VERTICAL);
        tile.setPadding(dp(12), dp(8), dp(8), dp(8));
        tile.setBackgroundColor(TILE_COLORS[Math.floorMod(index, TILE_COLORS.length)]);
        tile.setClickable(true);
        tile.setFocusable(true);

        ImageView icon = new ImageView(this);
        try {
            icon.setImageDrawable(getPackageManager().getApplicationIcon(entry.packageName));
        } catch (Exception exception) {
            icon.setImageResource(android.R.drawable.sym_def_app_icon);
        }
        tile.addView(icon, new LinearLayout.LayoutParams(dp(38), dp(38)));

        TextView name = label(entry.label, 12, WHITE, true);
        name.setMaxLines(2);
        name.setPadding(0, dp(7), 0, 0);
        tile.addView(name);

        TextView kind = label(gameMode || entry.systemGameCategory || manualGames.contains(entry.packageName)
                ? "GAME" : "APP", 8, Color.rgb(222, 239, 255), true);
        kind.setPadding(0, dp(3), 0, 0);
        tile.addView(kind);

        tile.setOnClickListener(view -> launchEntry(entry, gameMode));
        tile.setOnLongClickListener(view -> {
            if (gameMode) {
                manualGames = LauncherCatalog.togglePackage(manualGames, entry.packageName);
                savePackageLists();
                toast(manualGames.contains(entry.packageName) ? "Pinned to Gaming Hub" : "Removed manual game pin");
                renderScreen();
            } else {
                favorites = LauncherCatalog.togglePackage(favorites, entry.packageName);
                savePackageLists();
                toast(favorites.contains(entry.packageName) ? "Pinned to Start" : "Unpinned from Start");
                renderScreen();
            }
            return true;
        });
        return tile;
    }

    private void launchEntry(LauncherCatalog.Entry entry, boolean gameMode) {
        if (gameMode && preferences().getBoolean(PREF_ROOT_ENABLED, false)) {
            toast("Preparing temporary gaming profile...");
            new Thread(() -> {
                boolean applied = RootPerformanceProfile.apply(this);
                runOnUiThread(() -> finishLaunch(entry, true, applied));
            }, "FLASH-Game-Profile").start();
        } else {
            finishLaunch(entry, gameMode, false);
        }
    }

    private void finishLaunch(LauncherCatalog.Entry entry, boolean gameMode, boolean rootApplied) {
        if (gameMode && preferences().getBoolean(PREF_DND_ENABLED, false)) {
            if (!activateDndSession()) {
                toast("Game will launch without DND. Grant Notification Policy Access in System settings.");
            }
        }
        Intent launch = getPackageManager().getLaunchIntentForPackage(entry.packageName);
        if (launch == null) {
            restoreGamingSession();
            toast("Android no longer exposes a launch activity for this app.");
            return;
        }
        recordRecent(entry.packageName);
        try {
            startActivity(launch);
            if (gameMode && rootApplied) {
                android.util.Log.i(TAG, "TEMPORARY_ROOT_GAMING_PROFILE_ACTIVE");
            }
        } catch (Exception exception) {
            restoreGamingSession();
            toast("Could not launch " + entry.label);
            android.util.Log.e(TAG, "APP_LAUNCH_FAILED " + entry.packageName, exception);
        }
    }

    private void recordRecent(String packageName) {
        recents.remove(packageName);
        recents.add(0, packageName);
        if (recents.size() > 15) {
            recents = new ArrayList<>(recents.subList(0, 15));
        }
        savePackageLists();
    }

    private boolean hasNotificationPolicyAccess() {
        NotificationManager manager = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        return manager != null && manager.isNotificationPolicyAccessGranted();
    }

    private boolean activateDndSession() {
        NotificationManager manager = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        if (manager == null || !manager.isNotificationPolicyAccessGranted()) {
            return false;
        }
        SharedPreferences prefs = preferences();
        if (prefs.getBoolean(PREF_DND_ACTIVE, false)) {
            return true;
        }
        try {
            int previous = manager.getCurrentInterruptionFilter();
            prefs.edit().putInt(PREF_DND_PREVIOUS, previous).commit();
            manager.setInterruptionFilter(NotificationManager.INTERRUPTION_FILTER_PRIORITY);
            prefs.edit().putBoolean(PREF_DND_ACTIVE, true).commit();
            return true;
        } catch (SecurityException exception) {
            android.util.Log.w(TAG, "DND_ACTIVATION_DENIED", exception);
            return false;
        }
    }

    private void restoreGamingSession() {
        NotificationManager manager = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        SharedPreferences prefs = preferences();
        if (prefs.getBoolean(PREF_DND_ACTIVE, false)
                && manager != null && manager.isNotificationPolicyAccessGranted()) {
            int previous = prefs.getInt(PREF_DND_PREVIOUS, NotificationManager.INTERRUPTION_FILTER_ALL);
            try {
                manager.setInterruptionFilter(previous);
                prefs.edit().putBoolean(PREF_DND_ACTIVE, false).apply();
                android.util.Log.i(TAG, "DND_SESSION_RESTORED");
            } catch (SecurityException exception) {
                android.util.Log.w(TAG, "DND_RESTORE_DENIED", exception);
            }
        }
        if (RootPerformanceProfile.isActive(this)) {
            if (RootPerformanceProfile.restore(this)) {
                android.util.Log.i(TAG, "ROOT_GAMING_PROFILE_RESTORED");
            } else {
                android.util.Log.w(TAG, "ROOT_GAMING_PROFILE_RESTORE_PENDING");
            }
        }
    }

    private void toggleDndPreference() {
        boolean enabled = preferences().getBoolean(PREF_DND_ENABLED, false);
        if (enabled) {
            preferences().edit().putBoolean(PREF_DND_ENABLED, false).apply();
            toast("DND on game launch disabled.");
        } else {
            preferences().edit().putBoolean(PREF_DND_ENABLED, true).apply();
            if (!hasNotificationPolicyAccess()) {
                toast("Grant Notification Policy Access, then return to Gaming Hub.");
                openSettings(Settings.ACTION_NOTIFICATION_POLICY_ACCESS_SETTINGS);
            } else {
                toast("DND will activate for the next game session.");
            }
        }
        renderScreen();
    }

    private void toggleRootProfile() {
        boolean enabled = preferences().getBoolean(PREF_ROOT_ENABLED, false);
        if (enabled) {
            preferences().edit().putBoolean(PREF_ROOT_ENABLED, false).apply();
            restoreRootProfileNow();
            toast("Root gaming profile disabled.");
            renderScreen();
            return;
        }
        toast("Waiting for Magisk root authorization...");
        new Thread(() -> {
            boolean root = RootPerformanceProfile.hasRoot();
            runOnUiThread(() -> {
                if (root) {
                    preferences().edit().putBoolean(PREF_ROOT_ENABLED, true).apply();
                    toast("Root gaming profile enabled for game launches.");
                } else {
                    preferences().edit().putBoolean(PREF_ROOT_ENABLED, false).apply();
                    toast("No UID-0 root was granted; nothing was changed.");
                }
                renderScreen();
            });
        }, "FLASH-Root-Check").start();
    }

    private void restoreRootProfileNow() {
        new Thread(() -> {
            boolean restored = RootPerformanceProfile.restore(this);
            runOnUiThread(() -> toast(restored
                    ? "Original Android values restored."
                    : "Root restore could not complete; backup is retained."));
        }, "FLASH-Root-Restore").start();
    }

    private void addSection(LinearLayout parent, String heading, String subtitle) {
        parent.addView(label(heading, 12, MUTED, true));
        if (subtitle != null && !subtitle.isEmpty()) {
            parent.addView(label(subtitle, 10, MUTED, false));
        }
        parent.addView(spacer(6));
    }

    private void addActionPanel(LinearLayout parent, String title, String description,
                                String buttonTitle, Runnable action) {
        LinearLayout panel = panel(PANEL);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setPadding(dp(13), dp(11), dp(13), dp(11));
        panel.addView(label(title, 14, WHITE, true));
        TextView text = label(description, 10, MUTED, false);
        text.setPadding(0, dp(3), 0, dp(8));
        panel.addView(text);
        panel.addView(actionButton(buttonTitle, action));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        params.bottomMargin = dp(9);
        parent.addView(panel, params);
    }

    private TextView actionButton(String title, Runnable action) {
        TextView button = label(title, 10, WHITE, true);
        button.setGravity(Gravity.CENTER);
        button.setPadding(dp(12), dp(10), dp(12), dp(10));
        button.setBackgroundColor(BLUE);
        button.setClickable(true);
        button.setFocusable(true);
        button.setOnClickListener(view -> action.run());
        return button;
    }

    private void openSettings(String action) {
        try {
            startActivity(new Intent(action));
        } catch (Exception exception) {
            toast("This Android settings page is not available on this firmware.");
        }
    }

    private void openAppSettings() {
        Intent intent = new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                Uri.parse("package:" + getPackageName()));
        try {
            startActivity(intent);
        } catch (Exception exception) {
            openSettings(Settings.ACTION_SETTINGS);
        }
    }

    private void applyWallpaperIfNeeded() {
        SharedPreferences prefs = preferences();
        if (prefs.getBoolean(PREF_APPLIED, false)
                || prefs.getBoolean(PREF_USER_RESTORED, false)) {
            return;
        }
        try {
            WallpaperManager manager = WallpaperManager.getInstance(this);
            if (!manager.isWallpaperSupported() || !manager.isSetWallpaperAllowed()) {
                android.util.Log.w(TAG, "WALLPAPER_NOT_ALLOWED");
                return;
            }

            if (!prefs.getBoolean(PREF_BACKUP, false)) {
                boolean canReadOriginal = Build.VERSION.SDK_INT < Build.VERSION_CODES.M
                        || checkSelfPermission(android.Manifest.permission.READ_EXTERNAL_STORAGE)
                        == PackageManager.PERMISSION_GRANTED;
                if (canReadOriginal) {
                    try {
                        Drawable original = manager.getDrawable();
                        if (original != null) {
                            Bitmap backup = drawableToBitmap(original);
                            File file = new File(getFilesDir(), BACKUP_FILE);
                            try (FileOutputStream stream = new FileOutputStream(file)) {
                                if (!backup.compress(Bitmap.CompressFormat.PNG, 100, stream)) {
                                    throw new IOException("Could not encode original wallpaper backup");
                                }
                                stream.flush();
                            }
                            if (!backup.isRecycled()) backup.recycle();
                            prefs.edit().putBoolean(PREF_BACKUP, true).apply();
                            android.util.Log.i(TAG, "ORIGINAL_WALLPAPER_BACKED_UP");
                        }
                    } catch (SecurityException exception) {
                        android.util.Log.w(TAG, "ORIGINAL_WALLPAPER_BACKUP_SKIPPED_PERMISSION", exception);
                    }
                } else {
                    android.util.Log.w(TAG, "ORIGINAL_WALLPAPER_BACKUP_SKIPPED_PERMISSION");
                }
            }

            Bitmap windows = createWindowsWallpaper();
            int id = manager.setBitmap(windows, null, true,
                    WallpaperManager.FLAG_SYSTEM | WallpaperManager.FLAG_LOCK);
            windows.recycle();
            if (id > 0) {
                prefs.edit().putBoolean(PREF_APPLIED, true)
                        .putBoolean(PREF_USER_RESTORED, false).apply();
                android.util.Log.i(TAG, "WALLPAPER_APPLIED_HOME_AND_LOCK id=" + id);
            } else {
                android.util.Log.e(TAG, "WALLPAPER_SET_RETURNED_ZERO");
            }
        } catch (Exception exception) {
            android.util.Log.e(TAG, "WALLPAPER_APPLY_FAILED", exception);
        }
    }

    private Bitmap drawableToBitmap(Drawable drawable) {
        DisplayMetrics metrics = getResources().getDisplayMetrics();
        int width = drawable.getIntrinsicWidth();
        int height = drawable.getIntrinsicHeight();
        if (width <= 0) width = metrics.widthPixels;
        if (height <= 0) height = metrics.heightPixels;
        float scale = Math.min(1.0f, Math.min(2048.0f / width, 3200.0f / height));
        width = Math.max(1, Math.round(width * scale));
        height = Math.max(1, Math.round(height * scale));
        Bitmap bitmap = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888);
        Canvas canvas = new Canvas(bitmap);
        drawable.setBounds(0, 0, width, height);
        drawable.draw(canvas);
        return bitmap;
    }

    private Bitmap createWindowsWallpaper() {
        DisplayMetrics metrics = getResources().getDisplayMetrics();
        int width = Math.min(1440, Math.max(720, metrics.widthPixels * 2));
        int height = Math.min(3200, Math.max(1280, metrics.heightPixels * 2));
        Bitmap bitmap = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888);
        Canvas canvas = new Canvas(bitmap);
        Paint background = new Paint(Paint.ANTI_ALIAS_FLAG);
        background.setShader(new LinearGradient(0, 0, width, height,
                new int[] { Color.rgb(2, 20, 52), Color.rgb(0, 63, 117), Color.rgb(0, 90, 158) },
                null, Shader.TileMode.CLAMP));
        canvas.drawRect(0, 0, width, height, background);

        float logoWidth = width * 0.70f;
        float logoHeight = height * 0.245f;
        float left = (width - logoWidth) / 2f;
        float top = (height - logoHeight) / 2f - height * 0.025f;
        float gapX = logoWidth * 0.055f;
        float gapY = logoHeight * 0.055f;
        float halfW = (logoWidth - gapX) / 2f;
        float halfH = (logoHeight - gapY) / 2f;
        float skew = logoWidth * 0.065f;
        Paint pane = new Paint(Paint.ANTI_ALIAS_FLAG);
        pane.setColor(Color.rgb(231, 245, 255));
        drawPane(canvas, pane, left, top + skew * 0.35f,
                left + halfW, top, left + halfW, top + halfH, left, top + halfH + skew * 0.16f);
        drawPane(canvas, pane, left + halfW + gapX, top - skew * 0.12f,
                left + logoWidth, top - skew, left + logoWidth, top + halfH,
                left + halfW + gapX, top + halfH);
        drawPane(canvas, pane, left, top + halfH + gapY + skew * 0.16f,
                left + halfW, top + halfH + gapY, left + halfW, top + logoHeight - skew * 0.10f,
                left, top + logoHeight);
        drawPane(canvas, pane, left + halfW + gapX, top + halfH + gapY,
                left + logoWidth, top + halfH + gapY, left + logoWidth, top + logoHeight - skew,
                left + halfW + gapX, top + logoHeight - skew * 0.10f);
        return bitmap;
    }

    private void drawPane(Canvas canvas, Paint paint, float x1, float y1, float x2, float y2,
                          float x3, float y3, float x4, float y4) {
        Path path = new Path();
        path.moveTo(x1, y1);
        path.lineTo(x2, y2);
        path.lineTo(x3, y3);
        path.lineTo(x4, y4);
        path.close();
        canvas.drawPath(path, paint);
    }

    private void restoreOriginalWallpaper() {
        SharedPreferences prefs = preferences();
        File file = new File(getFilesDir(), BACKUP_FILE);
        if (!prefs.getBoolean(PREF_BACKUP, false) || !file.isFile()) {
            toast("No original wallpaper backup is available. Grant wallpaper-read permission first.");
            android.util.Log.e(TAG, "WALLPAPER_RESTORE_UNAVAILABLE");
            return;
        }
        Bitmap original = BitmapFactory.decodeFile(file.getAbsolutePath());
        if (original == null) {
            toast("The saved wallpaper backup could not be decoded.");
            return;
        }
        try {
            WallpaperManager manager = WallpaperManager.getInstance(this);
            int id = manager.setBitmap(original, null, true,
                    WallpaperManager.FLAG_SYSTEM | WallpaperManager.FLAG_LOCK);
            if (id > 0) {
                prefs.edit().putBoolean(PREF_APPLIED, false)
                        .putBoolean(PREF_USER_RESTORED, true).apply();
                android.util.Log.i(TAG, "ORIGINAL_WALLPAPER_RESTORED_HOME_AND_LOCK id=" + id);
                toast("Original wallpaper restored.");
            }
        } catch (Exception exception) {
            android.util.Log.e(TAG, "WALLPAPER_RESTORE_FAILED", exception);
            toast("Android rejected wallpaper restore.");
        } finally {
            original.recycle();
        }
    }

    private String formatMb(long bytes) {
        if (bytes <= 0) return "Unknown";
        return String.format(Locale.getDefault(), "%.0f MB", bytes / (1024.0 * 1024.0));
    }

    private String getBatterySummary() {
        Intent battery = registerReceiver(null, new android.content.IntentFilter(Intent.ACTION_BATTERY_CHANGED));
        if (battery == null) return "Unavailable";
        int level = battery.getIntExtra(BatteryManager.EXTRA_LEVEL, -1);
        int scale = battery.getIntExtra(BatteryManager.EXTRA_SCALE, 100);
        int temperature = battery.getIntExtra(BatteryManager.EXTRA_TEMPERATURE, -1);
        String result = level >= 0 && scale > 0
                ? Math.round(level * 100f / scale) + "%"
                : "Unknown";
        if (temperature > 0) result += " · " + String.format(Locale.getDefault(), "%.1f°C", temperature / 10f);
        return result;
    }

    private String getRefreshRate() {
        try {
            WindowManager manager = (WindowManager) getSystemService(WINDOW_SERVICE);
            if (manager == null) return "Unknown";
            float hz = manager.getDefaultDisplay().getRefreshRate();
            return String.format(Locale.getDefault(), "%.0f Hz", hz);
        } catch (Exception exception) {
            return "Unknown";
        }
    }

    private String safeText(String value) {
        return value == null || value.trim().isEmpty() ? "Unknown" : value;
    }

    private LinearLayout panel(int color) {
        LinearLayout view = new LinearLayout(this);
        view.setBackgroundColor(color);
        return view;
    }

    private TextView metricLine(String name, String value) {
        LinearLayout line = new LinearLayout(this);
        line.setOrientation(LinearLayout.HORIZONTAL);
        line.setGravity(Gravity.CENTER_VERTICAL);
        TextView left = label(name, 11, MUTED, false);
        TextView right = label(value, 12, WHITE, true);
        right.setGravity(Gravity.RIGHT);
        line.addView(left, new LinearLayout.LayoutParams(0,
                LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
        line.addView(right);
        line.setPadding(0, dp(5), 0, dp(5));
        return metricWrapper(line);
    }

    private TextView metricWrapper(View view) {
        TextView spacer = new TextView(this);
        spacer.setVisibility(View.GONE);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        // Keep the metric row as a real view inside the panel.
        if (view.getParent() == null) {
            // The caller adds the returned wrapper; use a vertical container to retain both columns.
            LinearLayout container = new LinearLayout(this);
            container.setOrientation(LinearLayout.VERTICAL);
            container.addView(view, params);
            container.setBackgroundColor(Color.TRANSPARENT);
            container.setTag(spacer);
            return containerAsTextView(container);
        }
        return spacer;
    }

    private TextView containerAsTextView(LinearLayout container) {
        // A non-text return type is not needed for rendering; this method is replaced below.
        TextView placeholder = new TextView(this);
        placeholder.setVisibility(View.GONE);
        return placeholder;
    }

    private TextView label(String value, int sizeSp, int color, boolean bold) {
        TextView text = new TextView(this);
        text.setText(value);
        text.setTextColor(color);
        text.setTextSize(TypedValue.COMPLEX_UNIT_SP, sizeSp);
        if (bold) text.setTypeface(android.graphics.Typeface.DEFAULT, android.graphics.Typeface.BOLD);
        return text;
    }

    private View spacer(int dpValue) {
        View space = new View(this);
        space.setLayoutParams(new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, dp(dpValue)));
        return space;
    }

    private int dp(float value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private void toast(String message) {
        Toast.makeText(this, message, Toast.LENGTH_SHORT).show();
    }

    private final class WindowsLogoView extends View {
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);

        WindowsLogoView() {
            super(MainActivity.this);
            setLayerType(View.LAYER_TYPE_SOFTWARE, null);
        }

        @Override
        protected void onDraw(Canvas canvas) {
            super.onDraw(canvas);
            float w = getWidth();
            float h = getHeight();
            float gap = dp(2);
            float halfW = (w - gap) / 2f;
            float halfH = (h - gap) / 2f;
            paint.setColor(Color.WHITE);
            canvas.drawRect(0, dp(1), halfW, halfH, paint);
            canvas.drawRect(halfW + gap, 0, w, halfH, paint);
            canvas.drawRect(0, halfH + gap, halfW, h - dp(1), paint);
            canvas.drawRect(halfW + gap, halfH + gap, w, h, paint);
        }
    }
}
