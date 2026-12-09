// World map lifecycle and projection adapted from TSPS 50f1ef12f.
import { WorldMapState } from "../../rs/map/WorldMapArea.js";
import { getWorldMapIcons } from "./WorldMapTileIcons.js";
import { WorldMapImageCache } from "./WorldMapImageCache.js";
import { WorldMapCompositeTextures } from "./WorldMapCompositeTexture.js";
import { applyPendingWorldMapDrag, resetWorldMapDrag } from "./WorldMapInput.js";

export const WORLD_MAP_GROUP_ID = 595;
export const WORLD_MAP_TARGET_UID = (161 << 16) | 18;
export const ORBS_TARGET_UID = (161 << 16) | 33;

export class WorldMapController {
    constructor(index, requestRender, worker) {
        this.index = index;
        this.requestRender = requestRender;
        this.worldMapState = WorldMapState.empty();
        this.worldMapIconCache = new Map();
        this.initArchiveRenderer(worker);
        this.compositeTextures = new WorldMapCompositeTextures(index, requestRender);
    }

    initArchiveRenderer(worker) {
        this.worker = worker;
        if (worker?.loadWorldMapTile && worker.cancelWorldMapTiles) {
            this.imageCache = new WorldMapImageCache(worker, this);
        }
    }

    load() {
        return this.loading ??= Promise.all([WorldMapState.load(this.index), this.mapElementTypeLoader?.init()]).then(([state]) => {
            state.setElementMetadataResolver(id => this.mapElementTypeLoader?.load(id));
            this.worldMapState = state;
            return state;
        }).catch(error => {
            this.loading = undefined;
            throw error;
        });
    }

    cancelInput() {
        this.pointerId = this.lastWorldMapClick = undefined;
        resetWorldMapDrag(this);
        this.pendingWorldMapDragDisplayX = this.pendingWorldMapDragDisplayY = undefined;
    }

    cycle() {
        applyPendingWorldMapDrag(this, this.requestRender);
        if (this.worldMapState.cycle()) this.requestRender();
    }

    setVars(vars) {
        this.worker?.setVars?.(vars)?.catch(error => console.warn("Could not update world map vars", error));
    }

    getWorldMapIcons(mapX, mapY, level) {
        return getWorldMapIcons(this, mapX, mapY, level);
    }

    getWorldMapCompositeTexture(renderer) {
        return this.compositeTextures.get(this.worldMapState.currentArea, renderer);
    }
}
