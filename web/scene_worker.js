import { actorGeometry, makeGeometry, squareHeight } from "./scene.js";

self.onmessage = async ({ data: { id, operation, payload } }) => {
    try {
        let result;
        let transfer = [];
        if (operation === "terrain") {
            const { scene, level, layers, heights } = payload;
            const [x, z] = scene.square.map(value => value * 64);
            result = makeGeometry(scene, level, layers,
                (u, v) => squareHeight(heights, level, x + u, z + v, scene));
            result.floor = result.geometry.slice(0, result.terrainEnd);
            transfer = [result.geometry.buffer, result.floor.buffer];
        } else if (operation === "npc") {
            const response = await fetch(`/scene/npc/${payload}.json`);
            if (response.status !== 404) {
                if (!response.ok) throw new Error("NPC assets are unavailable.");
                const model = await response.json();
                const geometry = actorGeometry(model.meshes, model.scale, model.recolor);
                result = { geometry, size: model.size };
                transfer = [geometry.buffer];
            }
        } else if (operation === "square") {
            const { url, required } = payload;
            const response = await fetch(url);
            if (response.ok) result = await response.json();
            else if (required || response.status !== 404) throw new Error("Scene assets are unavailable.");
        } else {
            throw new Error("Unknown scene worker operation.");
        }
        self.postMessage({ id, result }, transfer);
    } catch (error) {
        self.postMessage({ id, error: error.message });
    }
};
