package net.runelite.client.plugins.gpu;

import net.runelite.client.config.Config;
import net.runelite.client.config.ConfigGroup;
import net.runelite.client.config.ConfigItem;
import net.runelite.client.config.Range;

@ConfigGroup("gpu")
public interface BrowserGpuConfig extends Config {
    @Range(min = 10, max = 90)
    @ConfigItem(keyName = "drawDistance", name = "Draw distance",
        description = "Distance in tiles that WebGL2 draws around the camera.", position = 0)
    default int drawDistance() {
        return 30;
    }

    @Range(min = 0, max = 100)
    @ConfigItem(keyName = "fogDepth", name = "Fog depth",
        description = "Distance in tiles from the edge of the scene where fog begins. Zero disables fog.", position = 1)
    default int fogDepth() {
        return 6;
    }
}
