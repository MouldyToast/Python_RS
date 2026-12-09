import { OverheadPrayerOverlay } from "../../../ui/devoverlay/OverheadPrayerOverlay.js";
import { OverheadTextOverlay } from "../../../ui/devoverlay/OverheadTextOverlay.js";
import { ArchiveTypeLoader } from "../../../rs/config/TypeLoader.js";
import { HitSplatType } from "../../../rs/config/hitsplat/HitSplatType.js";
import { HealthBarDefinition } from "../../../rs/config/healthbar/HealthBarDefinition.js";
import { createOverlay } from "../../../ui/devoverlay/Overlay.js";
import { initHitsplatAssets } from "../../../ui/devoverlay/HitsplatOverlay.js";
import { initHealthBarAssets } from "../../../ui/devoverlay/HealthBarOverlay.js";

export async function initOverlays(renderer) {
    const client = renderer.osrsClient;
    const resources = renderer.startupSceneResources;
    if (!resources) return;
    const spriteCache = client.getSpriteCache(client.manifest);
    const index = client.loaderFactory.configIndex;
    const [hitsplats, healthBars] = await Promise.all([index.getArchive(32), index.getArchive(33)]);
    const definitions = renderer.overlayDefinitions = {
        hitsplats: new ArchiveTypeLoader(HitSplatType, hitsplats),
        healthBars: new ArchiveTypeLoader(HealthBarDefinition, healthBars),
        vars: () => client.cs2Vm?.varManager,
    };
    renderer.overheadPrayerOverlay = new OverheadPrayerOverlay(client.graphicsDefaults);
    const textFont = client.loginRenderer?.fonts?.get(496);
    if (textFont) {
        renderer.overheadTextOverlay = new OverheadTextOverlay();
        renderer.overheadTextOverlay.init(textFont);
    }
    const overlay = createOverlay(resources.gl, undefined, undefined, spriteCache, definitions);
    try {
        await overlay.init([
            ...initHitsplatAssets(definitions, client.loginRenderer?.fonts?.get(494)),
            ...initHealthBarAssets(definitions.healthBars),
        ]);
        renderer.startupOverlay = overlay;
    } catch (error) {
        overlay.dispose();
        throw error;
    }
}
