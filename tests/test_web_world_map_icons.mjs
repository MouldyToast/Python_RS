import assert from "node:assert/strict";
import { test } from "node:test";
import { WorldMapController } from "../web/game/worldMap/WorldMapController.js";
import { WorldMapArchiveRenderer } from "../web/rs/map/WorldMapArchiveRenderer.js";
import { packWorldMapCoord } from "../web/rs/map/WorldMapArea.js";

test("world map icon uses the active scenery transform before the first icon-bearing fallback", () => {
    const variants = new Map([[11, {mapFunctionId: 41}], [12, {mapFunctionId: 42}]]);
    const locTypeLoader = {load: id => variants.get(id)};
    const varManager = {getVarbit: () => 1};
    const renderer = new WorldMapArchiveRenderer({locTypeLoader, varManager});
    const loc = {
        transforms: [11, 12, -1],
        transform: (vars, loader) => loader.load([11, 12][vars.getVarbit(1)]),
    };
    assert.equal(renderer.resolveMapIconId(loc), 42);
    variants.get(12).mapFunctionId = -1;
    assert.equal(renderer.resolveMapIconId(loc), 41);
});

test("world map icons are kept until the last texture for their area and square is evicted", async () => {
    const square = {mapX: 20, mapY: 154, level: 0};
    const icon = {elementId: 8, category: 1058, spriteId: 1456, localX: 60, localY: 53,
        sourceX: 1524, sourceY: 10149, sourcePlane: 0, displayX: 1340, displayY: 9909, displayPlane: 0};
    const worker = {
        cancelWorldMapTiles() {},
        async loadWorldMapTile() { return {pixels: new Uint8Array(4), icons: [icon]}; },
    };
    const worldMap = new WorldMapController(undefined, () => {}, worker);
    const {worldMapState: state, imageCache} = worldMap;
    state.currentArea = {id: 32};
    // A frame may ask for icons before the first worker reply.
    assert.deepEqual(worldMap.getWorldMapIcons(20, 154, 0), []);
    imageCache.retainWorldMapImageTiles(state.currentArea, [square], 4, 4);
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(state.getIconsForTile(20, 154, 0)[0].coord, packWorldMapCoord({plane: 0, x: 1524, y: 10149}));
    assert.equal(worldMap.getWorldMapIcons(20, 154, 0)[0].displayX, 1340);
    imageCache.retainWorldMapImageTiles(state.currentArea, [square], 4, 8);
    await new Promise(resolve => setImmediate(resolve));
    imageCache.evict("32:20:154:0:4");
    assert.equal(worldMap.getWorldMapIcons(20, 154, 0).length, 1);
    state.currentArea = {id: 33};
    assert.equal(worldMap.getWorldMapIcons(20, 154, 0).length, 0);
    imageCache.evict("32:20:154:0:8");
    assert.deepEqual(state.getIconsForAreaTile(32, 20, 154, 0), []);
});
