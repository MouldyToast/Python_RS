package net.runelite.client;

import java.util.Properties;

public final class BrowserEndpoints {
    private static final String BUNDLED_ORIGIN = "http://127.0.0.1:43600";

    private BrowserEndpoints() { }

    public static void configure(String origin) {
        Properties properties = RuneLiteProperties.getProperties();
        for (String name : properties.stringPropertyNames()) {
            String value = properties.getProperty(name);
            if (value.equals(BUNDLED_ORIGIN) || value.startsWith(BUNDLED_ORIGIN + "/")) {
                properties.setProperty(name, origin + value.substring(BUNDLED_ORIGIN.length()));
            }
        }
    }
}
