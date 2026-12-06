import { getMapSquareId } from "./MapFileIndex.js";

export class MapFileLoader {
    constructor(mapIndex) {
        this.mapIndex = mapIndex;
    }

    async getTerrainData(mapX, mapY) {
        return (await this.mapIndex.getArchive(getMapSquareId(mapX, mapY)))?.get(0);
    }

    async getLocData(mapX, mapY) {
        return (await this.mapIndex.getArchive(getMapSquareId(mapX, mapY)))?.get(1);
    }
}
