package net.runelite.client.ui;

public final class SplashScreen {
    private SplashScreen() { }
    public static void init() { }
    public static void stop() { }
    public static boolean isOpen() { return false; }
    public static void stage(double progress, String title, String detail) {
        if (detail != null && !detail.isEmpty()) System.out.println("RuneLite startup: " + detail);
    }
    public static void stage(double progress, String title, String detail, String text) {
        stage(progress, title, detail);
    }
    public static void stage(double start, double end, String title, String detail, int done, int total, boolean mib) {
        stage(start, title, detail);
    }
}
