import { Dat2MapIndex, getMapSquareId } from "./MapFileIndex.js";

export class MapFileLoader {
    constructor(mapIndex) {
        this.mapIndex = mapIndex;
        this.mapFileIndex = new Dat2MapIndex(mapIndex.fileIds);
    }

    async getTerrainData(mapX, mapY) {
        return (await this.mapIndex.getArchive(getMapSquareId(mapX, mapY)))?.get(0);
    }

    async getLocData(mapX, mapY) {
        return (await this.mapIndex.getArchive(getMapSquareId(mapX, mapY)))?.get(1);
    }
}
