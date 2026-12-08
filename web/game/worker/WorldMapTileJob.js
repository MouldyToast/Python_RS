import { VarManager } from "../../rs/config/vartype/VarManager.js";
import { WorldMapArchiveRenderer } from "../../rs/map/WorldMapArchiveRenderer.js";

// The first render worker owns the map archives and shares its cache loaders with the scene.
export class WorldMapTileJob {
    constructor(factory, state, epoch = 0) {
        this.epoch = epoch;
        this.abort = new AbortController();
        this.rendererOptions = {
            worldMapIndex: factory.createIndex(19),
            geographyIndex: factory.createIndex(18),
            groundIndex: factory.createIndex(20),
            locTypeLoader: factory.getLocTypeLoader(),
            mapElementTypeLoader: state.mapElementTypeLoader,
            varManager: VarManager.fromSceneryVars({}),
            floorMaterialsLoader: state.floorMaterialsLoader,
            textureLoader: factory.getTextureLoader(),
            loadMapScenes: () => state.minimapImageRenderer.getMapScenes(),
            beforeRaster: async signal => {
                do {
                    await new Promise(resolve => setTimeout(resolve, 0));
                } while (state.scenePasses > 0 && !signal.aborted);
            },
        };
        this.renderer = new WorldMapArchiveRenderer(this.rendererOptions);
    }

    setVars(vars) {
        this.rendererOptions.varManager = VarManager.fromSceneryVars(vars);
    }

    cancel(epoch) {
        this.abort.abort();
        this.abort = new AbortController();
        this.epoch = epoch;
    }

    dispose() {
        this.abort.abort();
    }

    async load({area, mapX, mapY, pixelsPerTile, epoch}) {
        if (epoch !== this.epoch || this.abort.signal.aborted) return;
        return this.renderer.loadTile(area, mapX, mapY, pixelsPerTile, this.abort.signal);
    }
}
