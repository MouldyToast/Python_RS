import { WorldEntity } from "./WorldEntity.js";

export class WorldViewManager {
    worldViews = new Map();
    worldEntities = new Map();

    createWorldView({entityIndex, configId, sizeX, sizeZ, baseX, baseY, templateChunks, mapRegions}) {
        const entity = this.getWorldEntity(entityIndex) ?? new WorldEntity(entityIndex);
        entity.configId = configId;
        this.worldEntities.set(entityIndex, entity);
        const view = this.getWorldView(entityIndex);
        this.worldViews.set(entityIndex, {
            id: entityIndex, configId, baseX, baseY, templateChunks, mapRegions, locZone: view?.locZone,
            sizeX: sizeX * 8, sizeY: sizeZ * 8,
        });
    }

    findWorldViewAt(x, z) {
        for (const view of this.worldViews.values()) {
            if (x >= view.baseX && z >= view.baseY && x < view.baseX + view.sizeX && z < view.baseY + view.sizeY) return view;
        }
    }

    getWorldView(id) {
        return this.worldViews.get(id);
    }

    getWorldEntity(entityIndex) {
        return this.worldEntities.get(entityIndex);
    }

    removeWorldView(id) {
        this.worldViews.delete(id);
        this.worldEntities.delete(id);
    }

    interpolateEntities(cycle, cycleFraction) {
        for (const entity of this.worldEntities.values()) {
            entity.interpolatePath(cycle, cycleFraction);
        }
    }
}
