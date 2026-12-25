import { Dat2MapIndex, getMapSquareId } from "./MapFileIndex.js";

export class MapFileLoader {
    constructor(mapIndex) {
        this.mapIndex = mapIndex;
        this.mapFileIndex = new Dat2MapIndex(mapIndex.fileIds);
    }

    async getTerrainData(mapX, mapY) {
        const end = globalThis.sceneProbe?.span("terrainFile");
        const data = (await this.mapIndex.getArchive(getMapSquareId(mapX, mapY)))?.get(0);
        end?.();
        globalThis.sceneProbe?.count(data ? "terrain.available" : "terrain.missing");
        return data;
    }

    async getLocData(mapX, mapY) {
        const end = globalThis.sceneProbe?.span("locFile");
        const data = (await this.mapIndex.getArchive(getMapSquareId(mapX, mapY)))?.get(1);
        end?.();
        globalThis.sceneProbe?.count(data ? "loc.available" : "loc.missing");
        return data;
    }
}
