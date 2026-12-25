package com.flashhez777.win10launcher;

import java.util.ArrayList;
import java.util.Collection;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/** Pure launcher catalogue operations shared by Home, Apps and Gaming pages. */
public final class LauncherCatalog {
    private LauncherCatalog() {}

    public static final class Entry {
        public final String label;
        public final String packageName;
        public final boolean systemGameCategory;

        public Entry(String label, String packageName, boolean systemGameCategory) {
            this.label = label == null ? "" : label;
            this.packageName = packageName == null ? "" : packageName;
            this.systemGameCategory = systemGameCategory;
        }
    }

    public static List<Entry> filter(List<Entry> apps, String query, boolean gamesOnly) {
        return filter(apps, query, gamesOnly, new LinkedHashSet<String>());
    }

    public static List<Entry> filter(
            List<Entry> apps, String query, boolean gamesOnly, Set<String> manualGamePins) {
        String needle = query == null ? "" : query.trim().toLowerCase(Locale.ROOT);
        Set<String> pins = manualGamePins == null ? new LinkedHashSet<String>() : manualGamePins;
        List<Entry> result = new ArrayList<>();
        if (apps == null) {
            return result;
        }
        for (Entry entry : apps) {
            if (entry == null || entry.packageName.isEmpty()) {
                continue;
            }
            boolean isGame = entry.systemGameCategory || pins.contains(entry.packageName);
            if (gamesOnly && !isGame) {
                continue;
            }
            if (!needle.isEmpty()
                    && !entry.label.toLowerCase(Locale.ROOT).contains(needle)
                    && !entry.packageName.toLowerCase(Locale.ROOT).contains(needle)) {
                continue;
            }
            result.add(entry);
        }
        result.sort(Comparator.comparing(item -> item.label.toLowerCase(Locale.ROOT)));
        return result;
    }

    public static LinkedHashSet<String> parsePackages(String encoded) {
        LinkedHashSet<String> result = new LinkedHashSet<>();
        if (encoded == null || encoded.isEmpty()) {
            return result;
        }
        for (String line : encoded.split("\\n")) {
            String value = line.trim();
            if (!value.isEmpty() && value.matches("[A-Za-z0-9_]+(\\.[A-Za-z0-9_]+)+")) {
                result.add(value);
            }
        }
        return result;
    }

    public static String serializePackages(Collection<String> packages) {
        if (packages == null || packages.isEmpty()) {
            return "";
        }
        LinkedHashSet<String> clean = new LinkedHashSet<>();
        for (String value : packages) {
            if (value != null && value.matches("[A-Za-z0-9_]+(\\.[A-Za-z0-9_]+)+")) {
                clean.add(value);
            }
        }
        return String.join("\\n", clean);
    }

    public static LinkedHashSet<String> togglePackage(
            Collection<String> current, String packageName) {
        LinkedHashSet<String> result = new LinkedHashSet<>();
        if (current != null) {
            result.addAll(current);
        }
        if (packageName == null
                || !packageName.matches("[A-Za-z0-9_]+(\\.[A-Za-z0-9_]+)+")) {
            return result;
        }
        if (!result.add(packageName)) {
            result.remove(packageName);
        }
        return result;
    }

    public static List<Entry> recent(
            List<Entry> apps, List<String> packageOrder, int limit) {
        List<Entry> result = new ArrayList<>();
        if (apps == null || packageOrder == null || limit <= 0) {
            return result;
        }
        Map<String, Entry> byPackage = new LinkedHashMap<>();
        for (Entry entry : apps) {
            if (entry != null && !entry.packageName.isEmpty()) {
                byPackage.put(entry.packageName, entry);
            }
        }
        LinkedHashSet<String> seen = new LinkedHashSet<>();
        for (String packageName : packageOrder) {
            if (packageName == null || !seen.add(packageName)) {
                continue;
            }
            Entry entry = byPackage.get(packageName);
            if (entry != null) {
                result.add(entry);
                if (result.size() >= limit) {
                    break;
                }
            }
        }
        return result;
    }
}
