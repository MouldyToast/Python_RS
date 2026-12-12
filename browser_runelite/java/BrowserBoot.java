import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardCopyOption;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

public final class BrowserBoot {
    public static void main(String[] args) throws Exception {
        Path home = Paths.get("/files");
        Path cache = home.resolve("Python_RS\\.runelite-offline/jagexcache/oldschool/LIVE");
        Files.createDirectories(cache);
        System.setProperty("user.home", home.toString());
        System.setProperty("jagex.userhome", home.toString());

        Path installed = cache.resolve(".openrs2-2615-complete");
        if (!Files.exists(installed)) {
            try (ZipInputStream input = new ZipInputStream(Files.newInputStream(Paths.get("/app/cache.zip")))) {
                for (ZipEntry entry; (entry = input.getNextEntry()) != null;) {
                    String name = Paths.get(entry.getName()).getFileName().toString();
                    if (!entry.isDirectory() && name.matches("main_file_cache\\.(dat2|idx\\d+)")) {
                        Files.copy(input, cache.resolve(name), StandardCopyOption.REPLACE_EXISTING);
                    }
                }
            }
            BrowserCache.load(cache);
            Files.createFile(installed);
        } else {
            BrowserCache.load(cache);
        }
        net.runelite.client.RuneLite.main(args);
    }
}
