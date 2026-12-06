import { getMapSquareId } from "../../rs/map/MapFileIndex.js";
import { npcOwnerMapId } from "../npc/NpcRenderTemplate.js";
import { TILE_FACES } from "../../floor.js";
import {
    HEIGHT_MAP_LAYERS, MAX_LEVELS, TILE_SURFACE_NONE, TILE_SURFACE_PLAIN, TILE_SURFACE_SHAPED,
} from "../../game/scene/TileSurface.js";

const MAP_SQUARE_SIZE = 64;
const UNITS_TILE_HEIGHT_BASIS = 8;

export const SCENE_BORDER_SIZE = 6;
export const HEIGHT_MAP_SIZE = MAP_SQUARE_SIZE + SCENE_BORDER_SIZE * 2;

function tileSurfaceKind(square, level, tile) {
    // Scene.applyBridgeLinks shifts tile models down but leaves tileHeights alone.
    const bridge = square.planes[1].renderFlags?.[tile] & 2;
    const plane = square.planes[level + Number(Boolean(bridge))];
    if (!plane) return TILE_SURFACE_NONE;

    const [overlayColor, overlayTexture, shape, rotation] = plane.overlays[tile] ?? [null, null, -1, 0];
    const hasUnderlay = plane.colors[tile] != null || plane.floorTextures[tile] != null;
    const hasOverlay = overlayColor != null || overlayTexture != null;
    const modelShape = shape + 1;
    const hasFaces = TILE_FACES[modelShape][rotation].some(face => face.overlay ? hasOverlay : hasUnderlay);
    if (!hasFaces) return TILE_SURFACE_NONE;
    return modelShape <= 2 ? TILE_SURFACE_PLAIN : TILE_SURFACE_SHAPED;
}

export function loadHeightMapTextureData(scene, squares, height) {
    const baseX = scene.square[0] * MAP_SQUARE_SIZE - SCENE_BORDER_SIZE;
    const baseZ = scene.square[1] * MAP_SQUARE_SIZE - SCENE_BORDER_SIZE;
    const layerSize = HEIGHT_MAP_SIZE * HEIGHT_MAP_SIZE;
    const data = new Int16Array(HEIGHT_MAP_LAYERS * layerSize);
    for (let iz = 0; iz < HEIGHT_MAP_SIZE; iz++) {
        const z = baseZ + iz;
        for (let ix = 0; ix < HEIGHT_MAP_SIZE; ix++) {
            const x = baseX + ix;
            const square = squares.get(`${x >> 6},${z >> 6}`);
            const tile = (x & 63) * MAP_SQUARE_SIZE + (z & 63);
            const index = iz * HEIGHT_MAP_SIZE + ix;
            for (let level = 0; level < MAX_LEVELS; level++) {
                data[level * layerSize + index] = Math.trunc(height(level, x, z) * 128 / UNITS_TILE_HEIGHT_BASIS);
                if (square) {
                    data[(MAX_LEVELS + level) * layerSize + index] = tileSurfaceKind(square, level, tile);
                }
            }
        }
    }
    return data;
}

export function squareNpcInstances(all, mapX, mapY, maxLevel) {
    const maxPlane = Math.max(0, maxLevel | 0);
    const mapId = getMapSquareId(mapX, mapY);
    return all.filter(instance => {
        if (instance.level > maxPlane) return false;
        if (typeof instance.worldViewId === "number" && instance.worldViewId >= 0) {
            const overlay = 200 + (instance.worldViewId | 0);
            return getMapSquareId(overlay, overlay) === mapId;
        }
        return npcOwnerMapId(instance) === mapId;
    });
}

export function createNpcRenderBundles(instances, models) {
    const grouped = new Map();
    for (const instance of instances) {
        let bundle = grouped.get(instance.type);
        if (!bundle) {
            bundle = { template: models.get(instance.type), instances: [] };
            grouped.set(instance.type, bundle);
        }
        bundle.instances.push(instance);
    }
    return Array.from(grouped.values());
}

// The instance build currently produces terrain fields for the geometry stage.
export class SdMapDataLoader {
    async load(state, input, signal) {
        const steps = state.sceneBuilder.buildInstanceSceneSteps(input.instance.templateChunks, signal);
        let deadline = performance.now() + 8;
        for (;;) {
            signal?.throwIfAborted();
            const step = await steps.next();
            if (step.done) return step.value;
            if (performance.now() >= deadline) {
                await new Promise(resolve => setTimeout(resolve, 0));
                deadline = performance.now() + 8;
            }
        }
    }
}
