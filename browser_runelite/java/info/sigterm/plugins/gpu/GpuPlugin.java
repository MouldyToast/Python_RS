package info.sigterm.plugins.gpu;

import com.google.inject.Provides;
import java.io.IOException;
import javax.inject.Inject;
import net.runelite.client.config.ConfigManager;
import net.runelite.client.eventbus.Subscribe;
import net.runelite.client.events.ConfigChanged;
import net.runelite.client.plugins.Plugin;
import net.runelite.client.plugins.PluginDescriptor;
import net.runelite.client.plugins.gpu.BrowserGpuConfig;
import net.runelite.client.plugins.gpu.BrowserScene;

@PluginDescriptor(
    name = "GPU (experimental)",
    configName = "GpuExperimental",
    description = "Render the game with WebGL2 in the browser",
    tags = {"gpu", "fog", "draw distance"},
    loadInSafeMode = false,
    conflicts = {"GPU"}
)
public final class GpuPlugin extends Plugin {
    @Inject
    private BrowserGpuConfig config;

    @Provides
    BrowserGpuConfig provideConfig(ConfigManager manager) {
        return manager.getConfig(BrowserGpuConfig.class);
    }

    @Override
    protected void startUp() throws IOException {
        if (!BrowserScene.enable(config)) {
            throw new IOException("WebGL2 could not start. Check the browser status for the reason.");
        }
    }

    @Override
    protected void shutDown() {
        BrowserScene.disable();
    }

    @Subscribe
    public void onConfigChanged(ConfigChanged event) {
        if ("gpu".equals(event.getGroup())) {
            BrowserScene.updateConfig(config);
        }
    }
}
