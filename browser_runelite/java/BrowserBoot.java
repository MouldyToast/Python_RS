import com.google.inject.Injector;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Arrays;
import net.runelite.api.Client;
import net.runelite.api.GameState;
import net.runelite.client.BrowserEndpoints;
import net.runelite.client.RuneLite;
import net.runelite.client.plugins.gpu.BrowserScene;
import net.runelite.client.ui.DrawManager;
import net.runelite.client.ui.SplashScreen;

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
        BrowserEndpoints.configure(System.getProperty("pythonrs.browser.origin", "http://127.0.0.1:43600"));
        if (profile) {
            BrowserProfile.mark("cache-start");
        }
        SplashScreen.browserStage("Opening the revision 239 cache archive", false);
        BrowserCache.load(Paths.get("/app/cache.zip"));
        if (profile) {
            BrowserProfile.mark("cache-ready");
        }
        SplashScreen.browserStage("Initializing RuneLite", false);
        RuneLite.main(args);
        watchTitleScreen();
        if (profile) {
            BrowserProfile.start();
        }
        if (webgl) {
            BrowserScene.start(profile);
        }
    }

    private static void watchTitleScreen() {
        Injector injector = RuneLite.getInjector();
        if (injector == null) {
            SplashScreen.browserStage("RuneLite initialization stopped. Check the browser console for the error", true);
            return;
        }
        SplashScreen.browserStage("Waiting for the RuneLite title screen", false);
        Client client = injector.getInstance(Client.class);
        DrawManager drawManager = injector.getInstance(DrawManager.class);
        drawManager.registerEveryFrameListener(new Runnable() {
            @Override
            public void run() {
                if (client.getGameState() == GameState.LOGIN_SCREEN) {
                    SplashScreen.browserStage("RuneLite title screen ready", true);
                    drawManager.unregisterEveryFrameListener(this);
                }
            }
        });
    }
}
