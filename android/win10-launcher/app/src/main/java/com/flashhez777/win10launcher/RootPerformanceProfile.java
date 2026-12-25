package com.flashhez777.win10launcher;

import android.content.Context;
import android.content.SharedPreferences;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.util.concurrent.TimeUnit;

/**
 * Opt-in, temporary root gaming profile. It only disables Android UI animation
 * scales and returns the developer background-process limit to its normal default.
 * It never changes CPU/GPU clocks, thermal policy, kernel parameters or app processes.
 */
public final class RootPerformanceProfile {
    private static final String PREFS = "flash_root_gaming_profile";
    private static final String ACTIVE = "active";
    private static final String[] KEYS = {
            "window_animation_scale",
            "transition_animation_scale",
            "animator_duration_scale",
            "background_process_limit"
    };
    private static final String[] VALUES = {"0", "0", "0", "-1"};

    private RootPerformanceProfile() {}

    public static boolean hasRoot() {
        String uid = runRoot("id -u");
        return "0".equals(uid);
    }

    public static boolean isActive(Context context) {
        return context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .getBoolean(ACTIVE, false);
    }

    public static boolean apply(Context context) {
        SharedPreferences preferences =
                context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        if (preferences.getBoolean(ACTIVE, false)) {
            return true;
        }
        if (!hasRoot()) {
            return false;
        }

        SharedPreferences.Editor backup = preferences.edit();
        for (String key : KEYS) {
            String value = runRoot("settings get global " + key);
            if (value == null || value.isEmpty()) {
                return false;
            }
            backup.putString("before_" + key, value);
        }
        backup.putBoolean("has_backup", true);
        if (!backup.commit()) {
            return false;
        }

        StringBuilder command = new StringBuilder();
        for (int i = 0; i < KEYS.length; i++) {
            if (command.length() > 0) {
                command.append(" && ");
            }
            command.append("settings put global ")
                    .append(KEYS[i]).append(' ').append(VALUES[i]);
        }
        command.append(" && echo FLASH_GAMING_PROFILE_APPLIED");
        String result = runRoot(command.toString());
        if (result == null || !result.contains("FLASH_GAMING_PROFILE_APPLIED")) {
            restore(context);
            return false;
        }
        boolean committed = preferences.edit().putBoolean(ACTIVE, true).commit();
        if (!committed) {
            restore(context);
            return false;
        }
        return true;
    }

    public static boolean restore(Context context) {
        SharedPreferences preferences =
                context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        if (!preferences.getBoolean("has_backup", false)) {
            return true;
        }
        StringBuilder command = new StringBuilder();
        for (String key : KEYS) {
            String value = preferences.getString("before_" + key, null);
            if (value == null) {
                return false;
            }
            if (!"null".equals(value)
                    && !value.matches("-?[0-9]+(\\.[0-9]+)?")) {
                return false;
            }
            if (command.length() > 0) {
                command.append(" && ");
            }
            if ("null".equals(value)) {
                command.append("settings delete global ").append(key);
            } else {
                command.append("settings put global ").append(key).append(' ').append(value);
            }
        }
        command.append(" && echo FLASH_GAMING_PROFILE_RESTORED");
        String result = runRoot(command.toString());
        if (result == null || !result.contains("FLASH_GAMING_PROFILE_RESTORED")) {
            return false;
        }
        return preferences.edit().putBoolean(ACTIVE, false)
                .putBoolean("has_backup", false).commit();
    }

    private static String runRoot(String command) {
        Process process = null;
        try {
            process = new ProcessBuilder("su", "-c", command)
                    .redirectErrorStream(true)
                    .start();
            StringBuilder output = new StringBuilder();
            try (BufferedReader reader = new BufferedReader(
                    new InputStreamReader(process.getInputStream()))) {
                String line;
                while ((line = reader.readLine()) != null) {
                    if (output.length() > 4096) {
                        break;
                    }
                    if (output.length() > 0) {
                        output.append('\n');
                    }
                    output.append(line);
                }
            }
            if (!process.waitFor(12, TimeUnit.SECONDS)) {
                process.destroy();
                return null;
            }
            if (process.exitValue() != 0) {
                return null;
            }
            return output.toString().trim();
        } catch (Exception exception) {
            if (process != null) {
                process.destroy();
            }
            return null;
        }
    }
}
