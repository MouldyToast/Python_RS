import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;

public final class BrowserBoot {
    public static void main(String[] args) throws Exception {
        Path home = Paths.get("/files");
        Files.createDirectories(home.resolve("Python_RS\\.runelite-offline/jagexcache/oldschool/LIVE"));
        System.setProperty("user.home", home.toString());
        System.setProperty("jagex.userhome", home.toString());
        BrowserCache.load(Paths.get("/app/cache.zip"));
        net.runelite.client.RuneLite.main(args);
    }
}
