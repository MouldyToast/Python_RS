import assert from "node:assert/strict";
import test from "node:test";
import {createPlayerAnimController} from "../web/game/PlayerAnimController.js";
import {isPlayerMoving, updateClient} from "../web/game/ecs/PlayerEcs.js";
import {receiveUpdate, updateInteractionRotations} from "../web/game/movement/PlayerMovementSync.js";
import {BuildSteps} from "../web/common/utils/BuildSteps.js";
import {SceneBuilder} from "../web/rs/scene/SceneBuilder.js";
import {Scene} from "../web/rs/scene/Scene.js";
import {WebGLMapSquare} from "../web/render/WebGLMapSquare.js";
import {getCollisionFlagAt} from "../web/render/render/collision.js";
import {CollisionFlag} from "../web/common/CollisionFlag.js";
import {scheduleLocGeometryUpdate} from "../web/render/render/locs.js";
import {actorPosition} from "../web/scene_actor.js";

const start = {id: 1, x: 3223, z: 3218, level: 0, orientation: 1536};
const middle = {x: 3224, z: 3218};
const end = {...start, x: 3224, z: 3217, traversal: 2};
const sequence = {frameIds: [1, 2], frameLengths: [10, 10], frameStep: 2, maxLoops: null};

const cornerCollision = (level, x, z) =>
    level === 0 && x === start.x && z === end.z ? 0x20100 : 0;
function fixture(collisionFlagAt = cornerCollision, actionSequence, initial = start) {
    let cycle = 0;
    let player = receiveUpdate(undefined, initial, 0);
    const animation = createPlayerAnimController({load: id => id === 424 && actionSequence ? actionSequence : sequence});
    const targets = {getNpc() {}, playerById() {}};
    return {
        receive(snapshot) { player = receiveUpdate(player, snapshot, cycle * 20, undefined, collisionFlagAt); },
        step(draws = 0) {
            const now = ++cycle * 20;
            updateInteractionRotations(player, targets, now);
            updateClient(player, now, animation.prepareAction(player, now));
            animation.tick([player], now);
            for (let i = 0; i < draws; i++) {
                actorPosition(player, now + i * 20 / draws);
                animation.sample(player, now + i * 20 / draws);
            }
            const {x, z, rotation, stepSpeed} = player.path;
            const {seqId, frame, frameCycle} = animation.sample(player, now);
            return {at: {x: (x - 64) / 128, z: (z - 64) / 128}, rotation, stepSpeed, seqId, frame, frameCycle};
        },
        get player() { return player; },
    };
}

// TSPS 88c79235, cache 2796: loc 10778 at (3223,3217,0) blocks the diagonal.
test("confirmed corner selects turn speed and directional poses on TSPS client cycles", () => {
    const replay = draws => {
        const game = fixture();
        game.receive(end);
        return Array.from({length: 41}, () => game.step(draws));
    };
    const rows = replay(0);
    assert.deepEqual(replay(5), rows);
    assert.deepEqual(rows[15].at, middle);
    assert.deepEqual(rows[16], {at: {x: 3224, z: 3217.96875}, rotation: 1568,
        stepSpeed: 4, seqId: 822, frame: 1, frameCycle: 7});
    assert.equal(rows[29].seqId, 819);
    assert.equal(rows[37].seqId, 824);
    assert.deepEqual(rows[39].at, {x: 3224, z: 3217});
    assert.equal(rows[40].seqId, 808);
    for (const {at} of rows) assert.ok(at.z === start.z || at.x === end.x);
});

test("an update mid-turn preserves the active leg and appends the new endpoint", () => {
    const game = fixture();
    game.receive(end);
    for (let i = 0; i < 30; i++) game.step();
    const {path} = game.player;
    assert.deepEqual({x: path.x, z: path.z}, {x: 3224 * 128 + 64, z: 3217 * 128 + 136});
    game.receive({...end, x: 3226});
    assert.equal(game.player.path, path);
    for (let i = 30; i < 40; i++) assert.equal(game.step().at.x, 3224);
    assert.deepEqual(game.step().at, {x: 3224.03125, z: 3217});
    for (let i = 41; i < 80; i++) game.step();
    assert.deepEqual(game.step().at, {x: 3226, z: 3217});
});

test("isolated and repeated two-tile runs arrive on the TSPS reference cycles", () => {
    for (const updates of [1, 6, 10]) {
        const game = fixture();
        const arrivals = [];
        for (let cycle = 0; cycle < updates * 32; cycle++) {
            if (cycle % 30 === 0 && cycle / 30 < updates) {
                game.receive({...start, x: start.x + 2 + cycle / 15});
            }
            const {at} = game.step();
            if (at.x > start.x && (at.x - start.x) % 2 === 0) arrivals.push(cycle + 1);
        }
        assert.deepEqual(arrivals, Array.from({length: updates}, (_, i) => (i + 1) * 32));
    }
});

test("a genuine diagonal walk advances both axes and a teleport or plane change clears the queue", () => {
    const game = fixture();
    game.receive({...end, traversal: 1});
    assert.deepEqual(game.step().at, {x: start.x + 2 / 128, z: start.z - 2 / 128});
    game.receive({...end, gait: "teleport"});
    assert.equal(isPlayerMoving(game.player), false);
    assert.deepEqual(game.step().at, {x: end.x, z: end.z});
    game.receive({...end, x: end.x + 1, level: 1});
    assert.equal(isPlayerMoving(game.player), false);
    assert.deepEqual(game.step().at, {x: end.x + 1, z: end.z});
});

test("a blocking action holds the queue and a backed-up run catches up after cancellation", () => {
    const game = fixture();
    Object.assign(sequence, {priority: 0, precedenceAnimating: 0});
    try {
        game.receive({...start, action: {seqId: 100, stamp: 1, receivedAt: 0, age: 0, delay: 0}});
        game.step();
        game.receive({...start, x: start.x + 2});
        const blocked = game.step();
        assert.equal(blocked.at.x, start.x);
        assert.equal(game.player.path.movementDelayCounter, 1);
        game.receive({...start, x: start.x + 4, action: {seqId: -1, stamp: 2}});
        const resumed = game.step();
        assert.equal(resumed.stepSpeed, 16);
        assert.equal(resumed.at.x, start.x + 16 / 128);
        assert.equal(game.player.path.movementDelayCounter, 0);
    } finally {
        delete sequence.priority;
        delete sequence.precedenceAnimating;
    }
});

test("a same-plane forced teleport approaches from the old position and clears walking", () => {
    const game = fixture();
    game.receive({...start, x: start.x + 2});
    game.step();
    const previous = game.player;
    game.receive({...end, gait: "teleport", forcedMovement: {id: 1, receivedAt: 20,
        startDeltaX: 0, startDeltaZ: 1, endDeltaX: 0, endDeltaZ: 0, direction: 0,
        startCycle: 3, endCycle: 6}});
    assert.equal(isPlayerMoving(game.player), false);
    assert.deepEqual(actorPosition(game.player, 20), actorPosition(previous, 20));
    game.step();
    game.step();
    assert.deepEqual(game.step().at, middle);
    game.step();
    game.step();
    assert.deepEqual(game.step().at, {x: end.x, z: end.z});
});

// TSPS 88c79235 evaluates exact move against the action frame before advancing it.
test("exact movement advances to the start, then waits for action-frame boundaries", () => {
    const actionSequence = {frameIds: [1, 2, 3], frameLengths: [4, 5, 3], frameStep: 3, maxLoops: 99};
    const game = fixture(undefined, actionSequence);
    const landing = {...start, x: start.x + 4};
    game.receive({...landing, gait: "teleport", action: {seqId: 424, stamp: 1, receivedAt: 0, age: 0, delay: 0},
        forcedMovement: {id: 1, receivedAt: 0, startDeltaX: -3, startDeltaZ: 0, endDeltaX: 0,
            endDeltaZ: 0, direction: 1024, startCycle: 3, endCycle: 11}});
    const rows = Array.from({length: 11}, () => game.step());
    assert.deepEqual(rows.slice(0, 5).map(row => row.at.x),
        [start.x + 0.5, start.x + 1, start.x + 1, start.x + 1, start.x + 1.75]);
    assert.equal(rows[0].rotation, 1504);
    assert.equal(rows[3].rotation, 1024);
    assert.equal(rows[4].frame, 1);
    assert.equal(rows[4].frameCycle, 1);
    assert.equal(rows[10].at.x, landing.x);
});

test("a delayed action waits for its captured path, while a same-tick step stays outside that snapshot", () => {
    const actionSequence = {frameIds: [1, 2], frameLengths: [4, 5], frameStep: 2, maxLoops: 99,
        priority: 2, precedenceAnimating: 1};
    const event = {seqId: 424, stamp: 1, receivedAt: 0, age: 0, delay: 3};
    const destination = {...start, x: start.x + 1, traversal: 1};
    const queued = fixture(undefined, actionSequence);
    queued.receive(destination);
    queued.receive({...destination, action: event});
    for (let i = 0; i < 31; i++) assert.notEqual(queued.step().seqId, 424);
    const arrival = queued.step();
    assert.equal(arrival.at.x, destination.x);
    assert.equal(arrival.seqId, 424);
    assert.equal(arrival.frameCycle, 0);
    assert.equal(queued.step().frameCycle, 1);

    const deferred = fixture(undefined, actionSequence);
    deferred.receive({...destination, action: event});
    assert.notEqual(deferred.step().seqId, 424);
    assert.notEqual(deferred.step().seqId, 424);
    assert.equal(deferred.step().seqId, 424);
    assert.equal(deferred.player.path.stepSpeed, 4);
});

test("cache loc collision reconstructs a compact run, while WALK keeps the confirmed diagonal", async () => {
    const [mx, mz] = [start.x >> 6, start.z >> 6];
    const offset = Scene.MAP_SQUARE_BORDER_SIZE;
    const span = 64 + 2 * offset;
    const locX = start.x & 63, locZ = end.z & 63;
    const position = (locX * 64 + locZ + 1) | 0x8000;
    const archive = Uint8Array.of(2, position >> 8, position & 255, 10 << 2, 0, 0);
    const builder = new SceneBuilder({getTerrainData: () => new Uint8Array(4*64*64*2),
        getLocData: (x, z) => x === mx && z === mz ? archive : undefined},
        {async init(){}, load: () => ({sizeX: 1, sizeY: 1, clipType: 2, blocksProjectile: true})});
    const source = {square: [mx, mz], terrainBorderRenderFlags: Array.from({length: 4}, () => new Uint8Array(span * span))};
    const host = {locReloadVersions: new Map()};
    const map = Object.assign(Object.create(WebGLMapSquare.prototype), {x: mx * 64, z: mz * 64});
    const meshes = new Map([[`${mx},${mz}`, map]]);
    const flagAt = (level, x, z) => getCollisionFlagAt(meshes, level, x, z);
    const snapshot = end;
    const signal = new AbortController().signal;
    const padded = await new BuildSteps(signal).run(builder.buildSceneSteps({
        square:[mx,mz], size:64, planes:Array.from({length:4}, () => ({locations:[]})), textureIds:[], sourceTextureIds:[],
    }, {underlays:[], overlays:[], components:{}}, {}, signal));
    assert.deepEqual(padded.collisionMaps,await builder.buildSquareCollision(source, {}, signal));
    const collisionDatas = structuredClone(padded.collisionMaps, {
        transfer:padded.collisionMaps.map(map => map.flags.buffer),
    });
    map.refreshLocSceneMetadata({collisionDatas});
    assert.equal(flagAt(0, start.x, end.z), 0x20100);

    const runner = fixture(flagAt);
    runner.receive(snapshot);
    assert.equal(runner.step().at.z, start.z);
    assert.equal(runner.player.path.queue.length, 1);
    const walker = fixture(flagAt);
    walker.receive({...snapshot, traversal: 1});
    assert.deepEqual(walker.step().at, {x: start.x + 2 / 128, z: start.z - 2 / 128});

    scheduleLocGeometryUpdate(host, mx, mz, "loc");
    clearTimeout(host.pendingLocReloadFlushTimer);
    assert.notEqual(host.locReloadVersions.get(`${mx},${mz}`), map.reloadVersion);
    assert.equal(flagAt(0, start.x, end.z), 0x20100);
    const opening = fixture(flagAt);
    opening.receive(snapshot);
    assert.equal(opening.step().at.z, start.z);

    map.refreshLocSceneMetadata({collisionDatas: await builder.buildSquareCollision(source, {
        locOverrides: [{x: start.x, y: end.z, level: 0, shape: 10, rotation: 0, locId: 1}],
    }, signal)});
    map.reloadVersion = 1;
    assert.equal(flagAt(0, start.x, end.z), 0);
    const clear = fixture(flagAt);
    clear.receive(snapshot);
    assert.deepEqual(clear.step().at, {x: start.x + 4 / 128, z: start.z - 4 / 128});

    const deck = fixture(() => 0x20100);
    deck.receive({...snapshot, onWorldEntity: true});
    assert.deepEqual(deck.step().at, {x: start.x + 4 / 128, z: start.z - 4 / 128});
});

// TSPS 7b4e8607: render/render/collision.ts returns the installed square's
// flags; PlayerMovementSync.buildRunTargetPath reconstructs RUN even while
// the replacement loc geometry is still queued (revision 243, cache 2796).
test("multi-corner RUN uses the same positions, facing and poses during loc reloads", () => {
    const initial = {...start, x: 100, z: 100};
    const endpoints = [[102,100], [104,101], [106,103], [108,104], [110,104],
        [112,103], [114,101], [116,100], [118,100]];
    const turns = new Map([[1, [103,100]], [3, [107,103]], [5, [111,104]], [7, [115,101]]]);
    const replay = reloading => {
        const host = {locReloadVersions: new Map([["1,1", 1]])};
        const map = Object.assign(Object.create(WebGLMapSquare.prototype), {x: 64, z: 64, reloadVersion: 1});
        map.refreshLocSceneMetadata({collisionDatas: Array.from({length: 4},
            () => ({sizeX: 64, sizeY: 64, flags: new Int32Array(64 * 64)}))});
        const meshes = new Map([["1,1", map]]);
        const game = fixture((level, x, z) => getCollisionFlagAt(meshes, level, x, z), undefined, initial);
        const rows = [];
        try {
            for (let tick = 0; tick < endpoints.length; tick++) {
                const [x, z] = endpoints[tick];
                if (reloading && turns.has(tick)) {
                    scheduleLocGeometryUpdate(host, x >> 6, z >> 6, "loc");
                    assert.notEqual(map.reloadVersion, host.locReloadVersions.get("1,1"));
                } else map.reloadVersion = host.locReloadVersions.get("1,1");
                game.receive({...initial, x, z, traversal: 2});
                if (turns.has(tick)) {
                    const [mx, mz] = turns.get(tick);
                    assert.deepEqual(game.player.path.queue.slice(-2), [
                        {x: mx * 128 + 64, z: mz * 128 + 64, traversal: 2},
                        {x: x * 128 + 64, z: z * 128 + 64, traversal: 2},
                    ]);
                }
                for (let cycle = 0; cycle < 30; cycle++) rows.push(game.step());
            }
            for (let cycle = 0; cycle < 120; cycle++) rows.push(game.step());
            assert.deepEqual(rows.at(-1).at, {x: 118, z: 100});
            return rows;
        } finally {
            clearTimeout(host.pendingLocReloadFlushTimer);
        }
    };
    assert.deepEqual(replay(true), replay(false));
});

test("missing collision tiles are blocked, not a reason to bypass the run route finder", () => {
    const map = {getRenderBaseTileX: () => 64, getRenderBaseTileY: () => 64,
        getLocalTileSpan: () => 64,
        getCollisionFlag: (_, x, z) => x === 37 && z === 36 ? undefined : 0};
    const meshes = new Map([["1,1", map]]);
    const flags = (level, x, z) => getCollisionFlagAt(meshes, level, x, z);
    assert.equal(flags(0, 101, 100), CollisionFlag.OBJECT_ROUTE_BLOCKER);
    assert.equal(flags(0, 128, 100), CollisionFlag.OBJECT_ROUTE_BLOCKER);
    const initial = {...start, x: 100, z: 100};
    for (const flagAt of [flags, (_, x, z) => x === 101 && z === 100 ? undefined : 0]) {
        const game = fixture(flagAt, undefined, initial);
        game.receive({...initial, x: 101, z: 101, traversal: 2});
        assert.deepEqual(game.player.path.queue, [
            {x: 100 * 128 + 64, z: 101 * 128 + 64, traversal: 2},
            {x: 101 * 128 + 64, z: 101 * 128 + 64, traversal: 2},
        ]);
        assert.deepEqual(game.step().at, {x: 100, z: 100 + 4 / 128});
    }
});

test("bridge collision demotes the loc and floor flag to the player's logical plane", () => {
    const scene = new Scene(4, 10, 10);
    const builder = new SceneBuilder({}, {});
    scene.tileRenderFlags[1][3][3] = 3;
    builder.addLocCollision(scene.collisionMaps[1], {sizeX: 1, sizeY: 1, clipType: 2}, 3, 3, 0, 0);
    builder.setFloorCollision(scene);
    scene.applyBridgeCollision();
    assert.equal(scene.collisionMaps[0].getFlag(3, 3), 0x200080);
    assert.equal(scene.collisionMaps[0].getFlag(2, 3), 8);
    assert.equal(scene.collisionMaps[1].getFlag(3, 3), 0);
});

test("Follow turns to a player's fine position even with a matching NPC slot", () => {
    const leader = receiveUpdate(undefined, {...start, x: start.x - 2, serverId: 7}, 0);
    const npc = {...start, z: start.z + 1};
    const targets = {getNpc: id => id === 7 ? npc : undefined,
        playerById: id => id === leader.serverId ? leader : undefined};
    let follower = receiveUpdate(undefined, {...start, interactionIndex: 65536 + 7}, 0);
    updateInteractionRotations(follower, targets, 20);
    updateClient(follower, 20);
    assert.equal(follower.path.targetRot, 512);
    assert.equal(follower.path.rotation, 1568);
    leader.path.z += 128;
    follower = receiveUpdate(follower, {...start, x: start.x + 1, interactionIndex: 65536 + 7}, 20);
    updateInteractionRotations(follower, targets, 40);
    updateClient(follower, 40);
    assert.equal(follower.path.targetRot, Math.trunc(Math.atan2(256, -128) * 1024 / Math.PI));
    assert.equal(follower.path.stepSpeed, 4);
    follower = receiveUpdate(follower, {...start, x: start.x + 1, interactionIndex: 7}, 40);
    updateInteractionRotations(follower, targets, 60);
    updateClient(follower, 60);
    assert.equal(follower.path.targetRot, Math.trunc(Math.atan2(4, -128) * (1024 / Math.PI)));
    follower = receiveUpdate(follower, {...start, x: start.x + 1}, 60);
    updateInteractionRotations(follower, targets, 80);
    updateClient(follower, 80);
    assert.equal(follower.path.interactionOrientation, undefined);
    assert.equal(follower.path.stepSpeed, 2);
});

test("a player lock displaces a queued turn and never falls through to a same-slot NPC", () => {
    const targets = {getNpc() { assert.fail("wrong target kind"); }, playerById() {}};
    const from = receiveUpdate(undefined, start, 0);
    from.pendingFaceDir = 256;
    const actor = receiveUpdate(from, {...start, interactionIndex: 65543}, 20);
    updateInteractionRotations(actor, targets, 40);
    updateClient(actor, 40);
    assert.equal(actor.path.targetRot, 0); // r243 entity fallback
    assert.equal(actor.pendingFaceDir, undefined);
    const leader = receiveUpdate(undefined, start, 0);
    targets.playerById = () => leader;
    updateInteractionRotations(actor, targets, 60);
    assert.equal(actor.path.interactionOrientation, undefined); // overlapping
    leader.path.x += 128;
    actor.forcedMove = {end: 100};
    updateInteractionRotations(actor, targets, 80);
    assert.equal(actor.path.interactionOrientation, undefined);
    updateInteractionRotations(actor, targets, 120);
    assert.equal(actor.path.interactionOrientation, 1536);
});

test("player facing uses physical deck coordinates and the follower's heading", () => {
    const rider = receiveUpdate(undefined, {...start, worldViewId: 4, interactionIndex: 65543}, 0);
    const leader = receiveUpdate(undefined, {...start, x: 100, z: 102, interactionIndex: 65537}, 0);
    const movement = {x: 100.5, z: 100.5, centreX: start.x + 0.5, centreZ: start.z + 0.5, sin: 1, cos: 0};
    const renderer = {worldEntityAnimator: {getMovement: id => id === 4 ? movement : undefined},
        osrsClient: {worldViewManager: {getWorldView() {}, getWorldEntity: () => ({position: {orientation: 512}})}}};
    const targets = {renderer, playerById: id => id === 7 ? leader : rider};
    updateInteractionRotations(rider, targets, 20);
    updateInteractionRotations(leader, targets, 20);
    assert.equal(rider.path.interactionOrientation, 512);
    assert.equal(leader.path.interactionOrientation, 0);
});
