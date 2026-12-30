import { mapAreaAt } from "../MapAreas.js";

// Ground item mesh updates and map draws follow TSPS draw3.
export class GroundItemMeshes {
    models = new Map();
    groundItemStacks = new Map();

    constructor({worker, signal, textureSize, upload, release, uploadMaterials, assignMaterial, scheduleDraw}) {
        Object.assign(this, {worker, signal, textureSize, upload, release, uploadMaterials, assignMaterial, scheduleDraw});
    }

    async load(stack, key, entry) {
        const current = () => !this.signal.aborted && this.models.get(key) === entry;
        try {
            const model = await this.worker.queueLoad("ground-item", {
                id: stack.itemId, quantity: stack.quantity, textureSize: this.textureSize,
            }, this.signal);
            if (!current() || !model) return;
            for (const [id] of model.textures) this.assignMaterial(id);
            await this.uploadMaterials(model.textures, model.textureScrolls, current);
            if (!current()) return;
            for (let i = 8; i < model.geometry.length; i += 9) {
                const material = model.geometry[i];
                const texture = Math.floor(material);
                if (texture < 0) continue;
                const layer = this.assignMaterial(texture);
                model.geometry[i] = layer === undefined ? -1 : layer + material - texture;
            }
            entry.mesh = {buffer: this.upload(model.geometry, model.faceBias), opaqueEnd: model.opaqueEnd, count: model.geometry.length};
            this.scheduleDraw();
        } catch (error) {
            if (current()) {
                entry.retryAt = performance.now() + 3000;
                console.warn("Could not prepare ground item", stack.itemId, error);
            }
        }
    }

    updateGroundItemMeshes(stacks, objTypes) {
        this.groundItemStacks.clear();
        for (const stack of stacks) {
            const {x, y, level} = stack.tile;
            const key = `${stack.worldViewId ?? -1},${x >> 6},${y >> 6},${stack.worldViewId === undefined ? level : -1}`;
            if (!this.groundItemStacks.has(key)) this.groundItemStacks.set(key, []);
            this.groundItemStacks.get(key).push(stack);
        }
        this.objTypes = objTypes;
    }

    rebuildGroundItemsForMap(square, level, draw, area) {
        const plane = square.worldViewId === undefined ? level : -1;
        const stacks = square.size ? [...this.groundItemStacks.values()].flat().filter(stack =>
            stack.worldViewId === undefined && stack.tile.level === plane &&
            stack.tile.x >= square.x && stack.tile.x < square.x + square.size &&
            stack.tile.y >= square.z && stack.tile.y < square.z + square.size) :
            this.groundItemStacks.get(`${square.worldViewId ?? -1},${square.x >> 6},${square.z >> 6},${plane}`);
        for (const stack of stacks ?? []) {
            const type = this.objTypes.get(stack.itemId);
            let quantity = 1;
            for (const threshold of type?.countCo ?? []) {
                if (threshold > 0 && stack.quantity >= threshold) quantity = threshold;
            }
            const key = `${stack.itemId}:${quantity}`;
            let entry = this.models.get(key);
            if (!entry || entry.retryAt <= performance.now()) {
                entry = {};
                this.models.set(key, entry);
                void this.load({...stack, quantity}, key, entry);
            }
            this.models.delete(key);
            this.models.set(key, entry);
            if (entry.mesh && draw && (area === undefined || mapAreaAt(stack.tile.x, stack.tile.y) === area)) {
                draw(entry.mesh, stack);
            }
        }
    }

    endFrame() {
        while (this.models.size > 128) {
            const [key, entry] = this.models.entries().next().value;
            if (entry.mesh) this.release(entry.mesh.buffer);
            this.models.delete(key);
        }
    }

    dispose() {
        for (const entry of this.models.values()) if (entry.mesh) this.release(entry.mesh.buffer);
        this.models.clear();
        this.groundItemStacks.clear();
    }
}
