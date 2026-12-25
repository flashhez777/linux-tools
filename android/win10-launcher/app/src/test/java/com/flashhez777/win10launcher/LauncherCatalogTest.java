package com.flashhez777.win10launcher;

import org.junit.Test;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import static org.junit.Assert.*;

public final class LauncherCatalogTest {
    private LauncherCatalog.Entry app(String label, String pkg, boolean game) {
        return new LauncherCatalog.Entry(label, pkg, game);
    }

    @Test
    public void searchMatchesLabelsAndPackageNamesCaseInsensitively() {
        List<LauncherCatalog.Entry> apps = Arrays.asList(
                app("Zeta Racing", "com.games.zeta", true),
                app("Camera", "com.android.camera", false),
                app("Steam Link", "com.valvesoftware.steamlink", false)
        );

        List<LauncherCatalog.Entry> result = LauncherCatalog.filter(apps, "STEAM", false);

        assertEquals(1, result.size());
        assertEquals("com.valvesoftware.steamlink", result.get(0).packageName);
    }

    @Test
    public void gamesViewIncludesDetectedGamesAndManualPinsOnly() {
        List<LauncherCatalog.Entry> apps = Arrays.asList(
                app("Camera", "com.android.camera", false),
                app("Arena", "com.game.arena", true),
                app("Browser", "org.browser.app", false)
        );
        LinkedHashSet<String> manualPins = new LinkedHashSet<>();
        manualPins.add("org.browser.app");

        List<LauncherCatalog.Entry> result = LauncherCatalog.filter(apps, "", true, manualPins);

        assertEquals(Arrays.asList("com.game.arena", "org.browser.app"),
                Arrays.asList(result.get(0).packageName, result.get(1).packageName));
    }

    @Test
    public void packageSetRoundTripsInStableOrderAndIgnoresDuplicates() {
        LinkedHashSet<String> parsed = LauncherCatalog.parsePackages(
                "com.one\n\n com.two \ncom.one\n");
        assertEquals(Arrays.asList("com.one", "com.two"), new ArrayList<>(parsed));
        assertEquals("com.one\ncom.two", LauncherCatalog.serializePackages(parsed));
    }

    @Test
    public void togglingPackageAddsAndRemovesItWithoutReorderingOthers() {
        LinkedHashSet<String> initial = new LinkedHashSet<>(Arrays.asList("com.one", "com.two"));
        LinkedHashSet<String> added = LauncherCatalog.togglePackage(initial, "com.three");
        assertEquals(Arrays.asList("com.one", "com.two", "com.three"), new ArrayList<>(added));
        LinkedHashSet<String> removed = LauncherCatalog.togglePackage(added, "com.two");
        assertEquals(Arrays.asList("com.one", "com.three"), new ArrayList<>(removed));
    }

    @Test
    public void recentEntriesFollowRecencyAndIgnoreUninstalledPackages() {
        List<LauncherCatalog.Entry> apps = Arrays.asList(
                app("Alpha", "com.alpha", false),
                app("Beta", "com.beta", true)
        );
        List<LauncherCatalog.Entry> recent = LauncherCatalog.recent(
                apps, Arrays.asList("com.beta", "com.missing", "com.alpha"), 5);
        assertEquals(Arrays.asList("com.beta", "com.alpha"),
                Arrays.asList(recent.get(0).packageName, recent.get(1).packageName));
    }

    @Test
    public void recentEntriesRespectTheRequestedLimit() {
        List<LauncherCatalog.Entry> apps = Arrays.asList(
                app("Alpha", "com.alpha", false),
                app("Beta", "com.beta", false),
                app("Gamma", "com.gamma", false)
        );
        assertEquals(2, LauncherCatalog.recent(
                apps, Arrays.asList("com.gamma", "com.beta", "com.alpha"), 2).size());
    }
}
