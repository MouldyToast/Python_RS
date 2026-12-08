// Cache-backed overview and main-view underlay from TSPS WorldMapCompositeTextures.
import { WORLD_MAP_GROUP } from "../../rs/map/WorldMapArea.js";

export class WorldMapCompositeTextures {
    constructor(index, onLoaded) {
        this.index = index;
        this.onLoaded = onLoaded;
        this.loaded = new Map();
    }

    get(area, renderer) {
        if (!this.index || !area) return;
        if (!this.loaded.has(area.id)) {
            this.loaded.set(area.id, null);
            this.index.getArchive(WORLD_MAP_GROUP.compositetexture).then(async files => {
                const bytes = files?.get(area.id);
                if (!bytes) return;
                const image = await createImageBitmap(new Blob([bytes]));
                try {
                    this.loaded.set(area.id, renderer.texture(image, true));
                    this.onLoaded();
                } finally {
                    image.close();
                }
            }).catch(error => console.warn("Could not load world map composite texture", area.id, error));
        }
        return this.loaded.get(area.id);
    }
}
