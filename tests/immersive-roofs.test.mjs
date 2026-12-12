import assert from "node:assert/strict";
import { test } from "node:test";
import { ClientPluginManager } from "../web/game/plugins/ClientPluginManager.js";
import { ImmersiveRoofsPlugin } from "../web/game/plugins/immersiveroofs/ImmersiveRoofsPlugin.js";
import { findCutawayTiles } from "../web/game/plugins/immersiveroofs/RoofFootprints.js";
import { TILE_FLAG_UNDER_ROOF } from "../web/game/scene/TileRenderFlags.js";
import { RoofCutaway } from "../web/render/RoofCutaway.js";
import { computeFrameRoofPlaneLimit } from "../web/render/render/camera/roof.js";
import { pickSceneTerrain } from "../web/render/render/terrain/pick.js";
import { CORE_PLUGINS } from "../web/runelite/client/plugins/index.js";

test("Immersive Roofs is registered, defaults off and defers to Hide roofs", () => {
    assert.ok(CORE_PLUGINS.includes(ImmersiveRoofsPlugin));
    assert.equal(ImmersiveRoofsPlugin.descriptor.configKey, "immersiveroofs");
    const plugin = new ImmersiveRoofsPlugin();
    const clientPlugins = new ClientPluginManager();
    clientPlugins.add(plugin);
    const map = {getRenderBaseTileX: () => 0, getRenderBaseTileY: () => 0,
        getTileRenderFlag: (level, x, z) => level === 0 && x === 2 && z === 3 ? TILE_FLAG_UNDER_ROOF : 0,
        getRoofColumnGeometry: () => ({surfacePlanes: 0, attachmentPlanes: 0})};
    const mapManager = {getMapForWorldTile: () => map};
    const roofCutaway = new RoofCutaway();
    const osrsClient = {clientPlugins, stateMachine: {isLoggedIn: () => true}, roofsHidden: false};
    const host = {roofCutaway, mapManager, osrsClient};
    const playerTile = {x: 2, y: 3};
    const input = {playerRawPlane: 0, cameraPitch: 350, cameraTile: playerTile, playerTile,
        targetTile: playerTile, roofPlayerTile: playerTile};
    assert.equal(clientPlugins.roofCutawayEnabled(), false);
    assert.equal(computeFrameRoofPlaneLimit(host, mapManager, input), 0);
    plugin.setEnabledState(true);
    assert.equal(clientPlugins.roofCutawayEnabled(), true);
    assert.equal(computeFrameRoofPlaneLimit(host, mapManager, input), 3);
    assert.equal(roofCutaway.getMask(map).planes[3 * 64 + 2], 1);
    osrsClient.roofsHidden = true;
    assert.equal(computeFrameRoofPlaneLimit(host, mapManager, input), 0);
    assert.equal(roofCutaway.getMask(map), undefined);
});

test("hover follows connected upper floors across a square seam and includes their attachments", () => {
    const context = {
        playerPlane: 0,
        hoverTile: () => ({x: 67, y: 10, plane: 2}),
        tileFlags: (x, y, plane) => (y === 10 && plane === 0 && (x === 63 || x === 69)) ? TILE_FLAG_UNDER_ROOF : 0,
        columnGeometryAt: (x, y) => ({
            surfacePlanes: y === 10 ? ((x >= 63 && x <= 65 ? 2 : 0) | (x >= 65 && x <= 67 ? 4 : 0)) : 0,
            attachmentPlanes: x === 66 && y === 11 ? 4 : 0,
        }),
    };
    const tiles = findCutawayTiles(context);
    assert.deepEqual(new Set(tiles.map(tile => `${tile.x},${tile.y},${tile.plane}`)),
        new Set(["63,10,0", "64,10,0", "65,10,0", "66,10,0", "67,10,0", "66,11,0"]));
});

test("stationary roof hover uses the same indexed upper triangle after it is hidden", () => {
    const tile = 3 * 64 + 2;
    const terrainPickTileOffsets = new Uint32Array(64 * 64 + 1);
    terrainPickTileOffsets.fill(2, tile + 1);
    const floor = new Float32Array(54);
    for (const [i, [x, y, z]] of [[-30, 0, -29], [-29, 0, -29], [-30, 0, -28],
        [-30, 2, -29], [-29, 2, -29], [-30, 2, -28]].entries()) {
        floor.set([x, y, z], i * 9);
    }
    const square = {getRenderBaseTileX: () => 3200, getRenderBaseTileY: () => 3200,
        getLocalTileSpan: () => 64, floor, terrainPickTileOffsets, terrainPickTriangles: Uint32Array.of(0, 16 + 5)};
    const mapManager = {visibleMaps: [square], visibleMapCount: 1, getMapForWorldTile: () => square};
    const host = {mapManager, roofCutaway: new RoofCutaway(), roofPlaneLimit: 3};
    const ray = {eye: [3202.25, 4, 3203.25], direction: [0, -1, 0], near: 0, far: 10};
    const upper = {tileX: 3202, tileY: 3203, plane: 1, t: 2};
    assert.deepEqual(pickSceneTerrain(host, ray, true), upper);
    host.roofCutaway.update(mapManager, [{x: 3202, y: 3203, plane: 0}]);
    assert.deepEqual(pickSceneTerrain(host, ray), {...upper, plane: 0, t: 4});
    assert.deepEqual(pickSceneTerrain(host, ray, true), upper);
});
