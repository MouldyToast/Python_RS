import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Arrays;

public final class BrowserBoot {
    public static void main(String[] args) throws Exception {
        boolean profile = args.length > 0 && args[0].equals("--browser-profile");
        if (profile) {
            args = Arrays.copyOfRange(args, 1, args.length);
        }
        Path home = Paths.get("/files");
        Files.createDirectories(home.resolve("Python_RS\\.runelite-offline/jagexcache/oldschool/LIVE"));
        System.setProperty("user.home", home.toString());
        System.setProperty("jagex.userhome", home.toString());
        if (profile) {
            BrowserProfile.mark("cache-start");
        }
        BrowserCache.load(Paths.get("/app/cache.zip"));
        if (profile) {
            BrowserProfile.mark("cache-ready");
        }
        net.runelite.client.RuneLite.main(args);
        if (profile) {
            BrowserProfile.start();
        }
    }
}
