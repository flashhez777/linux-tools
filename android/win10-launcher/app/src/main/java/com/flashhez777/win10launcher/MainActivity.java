package com.flashhez777.win10launcher;

import android.app.Activity;
import android.app.WallpaperManager;
import android.app.role.RoleManager;
import android.content.ComponentName;
import android.content.Intent;
import android.content.SharedPreferences;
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
import android.graphics.drawable.BitmapDrawable;
import android.graphics.drawable.Drawable;
import android.os.Bundle;
import android.os.Build;
import android.util.DisplayMetrics;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.Window;
import android.widget.GridLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.Date;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

public final class MainActivity extends Activity {
    private static final String TAG = "FLASHWin10Launcher";
    private static final String ACTION_RESTORE_WALLPAPER =
            "com.flashhez777.win10launcher.RESTORE_WALLPAPER";
    private static final String PREFS = "flash_win10_launcher";
    private static final String PREF_BACKUP = "original_wallpaper_saved";
    private static final String PREF_APPLIED = "windows_wallpaper_applied";
    private static final String PREF_READ_PERMISSION_PROMPTED = "wallpaper_read_permission_prompted";
    private static final String BACKUP_FILE = "original-system-wallpaper.png";
    private static final int REQUEST_HOME_ROLE = 7301;
    private static final int REQUEST_WALLPAPER_READ_PERMISSION = 7302;

    private boolean setupReady = false;

    private final int[] tileColors = new int[] {
            Color.rgb(0, 120, 215),
            Color.rgb(0, 153, 188),
            Color.rgb(0, 99, 177),
            Color.rgb(104, 33, 122),
            Color.rgb(0, 153, 102),
            Color.rgb(202, 80, 16),
            Color.rgb(0, 120, 150),
            Color.rgb(85, 85, 85)
    };

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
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
            applyWallpaperIfNeeded();
        }
        if (getWindow() != null) {
            getWindow().setStatusBarColor(Color.rgb(6, 26, 54));
            getWindow().setNavigationBarColor(Color.rgb(6, 26, 54));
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
            if (resultCode == RESULT_OK) {
                android.util.Log.i(TAG, "HOME_ROLE_GRANTED");
            } else {
                android.util.Log.w(TAG, "HOME_ROLE_NOT_GRANTED");
            }
            requestWallpaperReadPermissionOrContinue();
        }
    }

    private void requestWallpaperReadPermissionOrContinue() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M
                && checkSelfPermission(android.Manifest.permission.READ_EXTERNAL_STORAGE)
                != PackageManager.PERMISSION_GRANTED) {
            SharedPreferences prefs = getSharedPreferences(PREFS, MODE_PRIVATE);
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
        applyWallpaperIfNeeded();
        renderHome();
    }

    private void applyWallpaperIfNeeded() {
        SharedPreferences prefs = getSharedPreferences(PREFS, MODE_PRIVATE);
        if (prefs.getBoolean(PREF_APPLIED, false)) {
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
                                    throw new IOException("Could not encode the original wallpaper backup");
                                }
                                stream.flush();
                            }
                            if (!backup.isRecycled()) {
                                backup.recycle();
                            }
                            prefs.edit().putBoolean(PREF_BACKUP, true).apply();
                            android.util.Log.i(TAG, "ORIGINAL_WALLPAPER_BACKED_UP");
                        } else {
                            android.util.Log.w(TAG, "ORIGINAL_WALLPAPER_UNAVAILABLE");
                        }
                    } catch (SecurityException exception) {
                        android.util.Log.w(TAG, "ORIGINAL_WALLPAPER_BACKUP_SKIPPED_PERMISSION", exception);
                    }
                } else {
                    android.util.Log.w(TAG, "ORIGINAL_WALLPAPER_BACKUP_SKIPPED_PERMISSION");
                }
            }

            Bitmap windows = createWindowsWallpaper();
            int id = manager.setBitmap(
                    windows,
                    null,
                    true,
                    WallpaperManager.FLAG_SYSTEM | WallpaperManager.FLAG_LOCK
            );
            windows.recycle();

            if (id > 0) {
                prefs.edit().putBoolean(PREF_APPLIED, true).apply();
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
        background.setShader(new LinearGradient(
                0, 0, width, height,
                new int[] {
                        Color.rgb(2, 20, 52),
                        Color.rgb(0, 63, 117),
                        Color.rgb(0, 90, 158)
                },
                null,
                Shader.TileMode.CLAMP
        ));
        canvas.drawRect(0, 0, width, height, background);

        float logoWidth = width * 0.70f;
        float logoHeight = height * 0.245f;
        float left = (width - logoWidth) / 2.0f;
        float top = (height - logoHeight) / 2.0f - height * 0.025f;
        float gapX = logoWidth * 0.055f;
        float gapY = logoHeight * 0.055f;
        float halfW = (logoWidth - gapX) / 2.0f;
        float halfH = (logoHeight - gapY) / 2.0f;
        float skew = logoWidth * 0.065f;

        Paint pane = new Paint(Paint.ANTI_ALIAS_FLAG);
        pane.setColor(Color.rgb(231, 245, 255));
        pane.setStyle(Paint.Style.FILL);

        drawPane(canvas, pane,
                left, top + skew * 0.35f,
                left + halfW, top,
                left + halfW, top + halfH,
                left, top + halfH + skew * 0.16f);

        drawPane(canvas, pane,
                left + halfW + gapX, top - skew * 0.12f,
                left + logoWidth, top - skew,
                left + logoWidth, top + halfH,
                left + halfW + gapX, top + halfH);

        drawPane(canvas, pane,
                left, top + halfH + gapY + skew * 0.16f,
                left + halfW, top + halfH + gapY,
                left + halfW, top + logoHeight - skew * 0.10f,
                left, top + logoHeight);

        drawPane(canvas, pane,
                left + halfW + gapX, top + halfH + gapY,
                left + logoWidth, top + halfH + gapY,
                left + logoWidth, top + logoHeight - skew,
                left + halfW + gapX, top + logoHeight - skew * 0.10f);

        return bitmap;
    }

    private void drawPane(
            Canvas canvas, Paint paint,
            float x1, float y1, float x2, float y2,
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
        SharedPreferences prefs = getSharedPreferences(PREFS, MODE_PRIVATE);
        File file = new File(getFilesDir(), BACKUP_FILE);
        if (!prefs.getBoolean(PREF_BACKUP, false) || !file.isFile()) {
            android.util.Log.e(TAG, "WALLPAPER_RESTORE_UNAVAILABLE");
            return;
        }
        Bitmap original = BitmapFactory.decodeFile(file.getAbsolutePath());
        if (original == null) {
            android.util.Log.e(TAG, "WALLPAPER_BACKUP_DECODE_FAILED");
            return;
        }
        try {
            WallpaperManager manager = WallpaperManager.getInstance(this);
            int id = manager.setBitmap(
                    original, null, true,
                    WallpaperManager.FLAG_SYSTEM | WallpaperManager.FLAG_LOCK
            );
            if (id > 0) {
                prefs.edit().putBoolean(PREF_APPLIED, false).apply();
                android.util.Log.i(TAG, "ORIGINAL_WALLPAPER_RESTORED_HOME_AND_LOCK id=" + id);
            } else {
                android.util.Log.e(TAG, "WALLPAPER_RESTORE_RETURNED_ZERO");
            }
        } catch (Exception exception) {
            android.util.Log.e(TAG, "WALLPAPER_RESTORE_FAILED", exception);
        } finally {
            original.recycle();
        }
    }

    private void renderHome() {
        Window window = getWindow();
        if (window != null) {
            window.setStatusBarColor(Color.rgb(6, 26, 54));
            window.setNavigationBarColor(Color.rgb(6, 26, 54));
        }

        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.setBackgroundColor(Color.rgb(6, 26, 54));

        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(dp(16), dp(28), dp(16), dp(20));
        scroll.addView(page);

        LinearLayout header = new LinearLayout(this);
        header.setGravity(Gravity.CENTER_VERTICAL);
        header.setOrientation(LinearLayout.HORIZONTAL);

        WindowsLogoView logo = new WindowsLogoView();
        header.addView(logo, new LinearLayout.LayoutParams(dp(42), dp(42)));

        LinearLayout labels = new LinearLayout(this);
        labels.setOrientation(LinearLayout.VERTICAL);
        labels.setPadding(dp(12), 0, 0, 0);
        TextView title = text("START", 26, Color.WHITE, true);
        TextView subtitle = text("WINDOWS 10 MOBILE", 10, Color.rgb(155, 201, 239), true);
        labels.addView(title);
        labels.addView(subtitle);
        header.addView(labels, new LinearLayout.LayoutParams(
                0, LinearLayout.LayoutParams.WRAP_CONTENT, 1.0f));

        TextView clock = text(new SimpleDateFormat("HH:mm", Locale.getDefault()).format(new Date()),
                24, Color.WHITE, false);
        header.addView(clock);
        page.addView(header);

        TextView date = text(
                new SimpleDateFormat("EEEE, d MMMM", Locale.getDefault()).format(new Date()),
                13, Color.rgb(205, 225, 245), false
        );
        LinearLayout.LayoutParams dateParams = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
        );
        dateParams.topMargin = dp(8);
        dateParams.bottomMargin = dp(18);
        page.addView(date, dateParams);

        TextView section = text("PINNED APPS", 12, Color.rgb(190, 218, 243), true);
        LinearLayout.LayoutParams sectionParams = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
        );
        sectionParams.bottomMargin = dp(8);
        page.addView(section, sectionParams);

        GridLayout grid = new GridLayout(this);
        int columns = Math.max(2, Math.min(4, getResources().getDisplayMetrics().widthPixels / dp(170)));
        grid.setColumnCount(columns);
        grid.setAlignmentMode(GridLayout.ALIGN_BOUNDS);
        grid.setUseDefaultMargins(false);

        List<ResolveInfo> apps = findLaunchableApps();
        int index = 0;
        for (ResolveInfo app : apps) {
            grid.addView(makeAppTile(app, index),
                    new GridLayout.LayoutParams(
                            GridLayout.spec(index / columns, 1f),
                            GridLayout.spec(index % columns, 1f)
                    ) {{
                        width = 0;
                        height = dp(112);
                        setMargins(dp(4), dp(4), dp(4), dp(4));
                    }});
            index++;
        }

        if (apps.isEmpty()) {
            TextView empty = text("No launchable apps were found.", 14, Color.WHITE, false);
            grid.addView(empty);
        }
        page.addView(grid);

        TextView footer = text("Tap a tile to open an app  •  Long-press is not required",
                11, Color.rgb(155, 201, 239), false);
        LinearLayout.LayoutParams footerParams = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
        );
        footerParams.topMargin = dp(18);
        page.addView(footer, footerParams);

        setContentView(scroll);
    }

    private List<ResolveInfo> findLaunchableApps() {
        Intent query = new Intent(Intent.ACTION_MAIN);
        query.addCategory(Intent.CATEGORY_LAUNCHER);
        List<ResolveInfo> matches = getPackageManager().queryIntentActivities(query, 0);
        List<ResolveInfo> apps = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        for (ResolveInfo info : matches) {
            if (info.activityInfo == null) continue;
            String packageName = info.activityInfo.packageName;
            if (getPackageName().equals(packageName) || !seen.add(packageName)) continue;
            if (getPackageManager().getLaunchIntentForPackage(packageName) != null) {
                apps.add(info);
            }
        }
        Collections.sort(apps, new Comparator<ResolveInfo>() {
            @Override
            public int compare(ResolveInfo left, ResolveInfo right) {
                String a = left.loadLabel(getPackageManager()).toString();
                String b = right.loadLabel(getPackageManager()).toString();
                return a.compareToIgnoreCase(b);
            }
        });
        return apps;
    }

    private View makeAppTile(final ResolveInfo info, int index) {
        LinearLayout tile = new LinearLayout(this);
        tile.setOrientation(LinearLayout.VERTICAL);
        tile.setGravity(Gravity.CENTER_VERTICAL);
        tile.setPadding(dp(12), dp(8), dp(8), dp(8));

        android.graphics.drawable.GradientDrawable background =
                new android.graphics.drawable.GradientDrawable();
        background.setColor(tileColors[index % tileColors.length]);
        background.setCornerRadius(dp(2));
        tile.setBackground(background);
        tile.setClickable(true);
        tile.setFocusable(true);

        ImageView icon = new ImageView(this);
        try {
            icon.setImageDrawable(info.loadIcon(getPackageManager()));
        } catch (Exception ignored) {
            icon.setImageResource(android.R.drawable.sym_def_app_icon);
        }
        tile.addView(icon, new LinearLayout.LayoutParams(dp(40), dp(40)));

        TextView label = text(info.loadLabel(getPackageManager()).toString(), 12, Color.WHITE, true);
        label.setMaxLines(2);
        label.setPadding(0, dp(7), 0, 0);
        tile.addView(label);

        final String packageName = info.activityInfo.packageName;
        tile.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View view) {
                Intent launch = getPackageManager().getLaunchIntentForPackage(packageName);
                if (launch != null) {
                    try {
                        startActivity(launch);
                    } catch (Exception exception) {
                        android.util.Log.e(TAG, "APP_LAUNCH_FAILED " + packageName, exception);
                    }
                }
            }
        });
        return tile;
    }

    private TextView text(String value, int sp, int color, boolean bold) {
        TextView view = new TextView(this);
        view.setText(value);
        view.setTextColor(color);
        view.setTextSize(TypedValue.COMPLEX_UNIT_SP, sp);
        if (bold) view.setTypeface(android.graphics.Typeface.DEFAULT, android.graphics.Typeface.BOLD);
        return view;
    }

    private int dp(float value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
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
            float left = 0;
            float top = h * 0.10f;
            float halfW = (w - gap) / 2.0f;
            float halfH = (h - gap) / 2.0f;
            paint.setColor(Color.WHITE);
            canvas.drawRect(left, top + dp(1), left + halfW, top + halfH, paint);
            canvas.drawRect(left + halfW + gap, top, w, top + halfH, paint);
            canvas.drawRect(left, top + halfH + gap, left + halfW, h - dp(1), paint);
            canvas.drawRect(left + halfW + gap, top + halfH + gap, w, h, paint);
        }
    }
}
