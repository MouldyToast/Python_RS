import com.google.inject.Injector;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import net.runelite.api.Client;
import net.runelite.api.GameState;
import net.runelite.api.Player;
import net.runelite.api.coords.LocalPoint;
import net.runelite.api.events.GameStateChanged;
import net.runelite.client.RuneLite;
import net.runelite.client.eventbus.EventBus;
import net.runelite.client.ui.DrawManager;

final class BrowserProfile implements Runnable {
    private static final long WINDOW_NS = 2_000_000_000L;

    private final Client client;
    private final List<Double> frameTimes = new ArrayList<>();
    private GameState lastGameState;
    private long regionLoadStart;
    private GameState previousState;
    private long lastFrame;
    private long windowStart;
    private long lastPress;
    private LocalPoint lastPosition;

    private BrowserProfile(Client client) {
        this.client = client;
        lastGameState = client.getGameState();
    }

    static void start() {
        Injector injector = RuneLite.getInjector();
        if (injector != null) {
            BrowserProfile profile = new BrowserProfile(injector.getInstance(Client.class));
            injector.getInstance(DrawManager.class).registerEveryFrameListener(profile);
            injector.getInstance(EventBus.class).register(GameStateChanged.class, profile::onGameState, 0);
        }
    }

    private void onGameState(GameStateChanged event) {
        GameState state = event.getGameState();
        if (state == GameState.LOADING && lastGameState == GameState.LOGGED_IN) {
            regionLoadStart = System.nanoTime();
        } else if (state != GameState.LOADING && regionLoadStart != 0) {
            long started = regionLoadStart;
            regionLoadStart = 0;
            if (state == GameState.LOGGED_IN) {
                regionLoad((System.nanoTime() - started) / 1_000_000.0);
            }
        }
        lastGameState = state;
    }

    static native void mark(String name);

    private static native void frameWindow(
        int frames, double elapsedMs, double medianMs, double p95Ms, double maxMs,
        int viewportWidth, int viewportHeight, int yaw, int pitch);

    private static native void mouseToMovement(double elapsedMs);

    private static native void regionLoad(double elapsedMs);

    @Override
    public void run() {
        long now = System.nanoTime();
        GameState state = client.getGameState();
        Player player = state == GameState.LOGGED_IN ? client.getLocalPlayer() : null;
        if (state != previousState) {
            if (state == GameState.LOGIN_SCREEN) {
                mark("title-draw");
            } else if (state == GameState.LOGGING_IN) {
                mark("login-draw");
            }
            previousState = state;
        }

        if (player == null) {
            frameTimes.clear();
            lastFrame = 0;
            lastPosition = null;
            lastPress = client.getMouseLastPressedMillis();
            return;
        }

        if (lastFrame == 0) {
            mark("world-draw");
            windowStart = now;
        } else {
            frameTimes.add((now - lastFrame) / 1_000_000.0);
        }
        lastFrame = now;

        LocalPoint position = player.getLocalLocation();
        long press = client.getMouseLastPressedMillis();
        if (lastPosition != null && !lastPosition.equals(position) && press != lastPress) {
            lastPress = press;
            long elapsed = System.currentTimeMillis() - press;
            if (elapsed >= 0 && elapsed <= 2_000) {
                mouseToMovement(elapsed);
            }
        }
        lastPosition = position;

        long elapsed = now - windowStart;
        if (elapsed >= WINDOW_NS && !frameTimes.isEmpty()) {
            Collections.sort(frameTimes);
            int frames = frameTimes.size();
            frameWindow(frames, elapsed / 1_000_000.0, percentile(0.5), percentile(0.95),
                frameTimes.get(frames - 1), client.getViewportWidth(), client.getViewportHeight(),
                client.getCameraYaw(), client.getCameraPitch());
            windowStart = now;
            frameTimes.clear();
        }
    }

    private double percentile(double quantile) {
        return frameTimes.get((int) Math.ceil(frameTimes.size() * quantile) - 1);
    }
}
