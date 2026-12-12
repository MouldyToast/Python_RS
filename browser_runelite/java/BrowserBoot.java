import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Arrays;
import net.runelite.client.plugins.gpu.BrowserScene;

public final class BrowserBoot {
    public static void main(String[] args) throws Exception {
        boolean profile = false;
        boolean webgl = false;
        int options = 0;
        while (options < args.length && args[options].startsWith("--browser-")) {
            profile |= args[options].equals("--browser-profile");
            webgl |= args[options].equals("--browser-webgl");
            options++;
        }
        args = Arrays.copyOfRange(args, options, args.length);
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
        if (webgl) {
            BrowserScene.start();
        }
    }
}
