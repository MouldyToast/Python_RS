import { handleInboundSync } from "../web/network/serverConnection/handlers/inboundSync.js";
import assert from "node:assert/strict";
import { test } from "node:test";
import { isMapWithinRenderDistance } from "../web/render/render/draw2.js";
import { MapManager, loadMap } from "../web/game/MapManager.js";

test("a new map window aborts obsolete downloads and installs the latest window", async () => {
    const staleRequests = [];
    const installed = [];
    const lastInstall = Promise.withResolvers();
    const finishing = Promise.withResolvers();
    const mapManager = new MapManager({ square: [50, 50] }, {
        signal: new AbortController().signal,
        parallelism: 2,
        readSquare(mx, mz, required, signal) {
            if (mx < 60) {
                staleRequests.push(signal);
                return new Promise((resolve, reject) => {
                    signal.addEventListener("abort", () => reject(signal.reason), { once: true });
                });
            }
            return Promise.resolve({ square: [mx, mz] });
        },
        async installSquare(key) {
            installed.push(key);
            if (installed.filter(key => key !== "50,50").length === 9) {
                lastInstall.resolve();
                await finishing.promise;
            }
            mapManager.setMesh(key, {bytes: 0});
        },
        releaseMesh() {},
        onDraw() {},
    });

    mapManager.update({ x: 51 * 64, z: 50 * 64 });
    assert.ok(staleRequests.length);
    mapManager.update({ x: 65 * 64 + 32, z: 65 * 64 + 32 });
    let ready = false;
    assert.equal(mapManager.isSceneReady(), false);
    const windowReady = mapManager.initialWindowReady.then(() => { ready = true; });
    await lastInstall.promise;
    assert.equal(ready, false);
    finishing.resolve();
    await windowReady;
    assert.equal(mapManager.isSceneReady(), true);
    assert.ok(staleRequests.every(signal => signal.aborted));
    assert.deepEqual(installed.slice(0, 2), ["50,50", "65,65"]);
    assert.equal(installed.length, 10);
    mapManager.dispose();
});

test("near squares finish login while farther squares are still downloading", async () => {
    const near = new Set(["49,49", "49,50", "50,49", "50,50"]);
    const reads = [];
    const installed = new Set();
    const far = Promise.withResolvers();
    const farInstalled = Promise.withResolvers();
    const mapManager = new MapManager({ square: [50, 50] }, {
        signal: new AbortController().signal,
        parallelism: 2,
        async readSquare(mx, mz) {
            const key = `${mx},${mz}`;
            reads.push(key);
            if (!near.has(key)) await far.promise;
            return { square: [mx, mz] };
        },
        installSquare(key) {
            installed.add(key);
            mapManager.setMesh(key, {bytes: 0});
        },
        releaseMesh() {},
        onDraw() { if (installed.size === 9) farInstalled.resolve(); },
    });

    mapManager.update({ x: 50 * 64 + 8, z: 50 * 64 + 8 });
    assert.equal(await mapManager.initialWindowReady, true);
    assert.deepEqual(installed, near);
    assert.deepEqual(new Set(reads.slice(0, 3)), new Set(["49,49", "49,50", "50,49"]));
    far.resolve();
    await farInstalled.promise;
    assert.equal(installed.size, 9);
    mapManager.dispose();
});

test("a stalled near source leaves a slot for visible geometry and gates offscreen work", async () => {
    const releaseNear = Promise.withResolvers();
    const optionalInstalled = Promise.withResolvers();
    const backgroundStarted = Promise.withResolvers();
    const events = [];
    const keys = new Set(["50,50", "49,50", "51,50", "50,52"]);
    const map = new MapManager(undefined, {
        clientState: {baseX: 3176, baseY: 3200},
        signal: new AbortController().signal,
        parallelism: 2,
        hasTerrain: (x, z) => keys.has(`${x},${z}`),
        async readSquare(x, z) {
            const key = `${x},${z}`;
            events.push(`read ${key}`);
            if (key === "49,50") await releaseNear.promise;
            if (key === "50,52") backgroundStarted.resolve();
            return {square: [x, z]};
        },
        installSquare(key) {
            events.push(`upload ${key}`);
            map.setMesh(key, {bytes: 0});
            if (key === "51,50") optionalInstalled.resolve();
        },
        releaseMesh() {},
        onDraw() {},
    });
    try {
        map.update({x: 3210, z: 3232}, false, 3210, 3232, 60);
        await optionalInstalled.promise;
        assert.deepEqual(events, [
            "read 50,50", "read 49,50", "upload 50,50", "read 51,50", "upload 51,50",
        ]);
        assert.equal(map.isSceneReady(), false);
        assert.equal(map.activeSquares.has("51,50"), false);
        releaseNear.resolve();
        assert.equal(await map.initialWindowReady, true);
        await backgroundStarted.promise;
        assert.deepEqual(events.slice(5, 7), ["upload 49,50", "read 50,52"]);
        assert.deepEqual([...map.activeSquares.keys()], ["50,50", "49,50", "51,50"]);
    } finally {
        releaseNear.resolve();
        map.dispose();
    }
});

test("a failed player square build cannot report the starting terrain ready", async t => {
    t.mock.method(console, "warn", () => {});
    const mapManager = new MapManager({ square: [50, 50] }, {
        signal: new AbortController().signal,
        parallelism: 2,
        async readSquare() {},
        async installSquare() { throw new Error("Could not build terrain"); },
        releaseMesh() {},
        onDraw() {},
    });
    mapManager.update({ x: 50 * 64, z: 50 * 64 });
    assert.equal(await mapManager.initialWindowReady, false);
    mapManager.dispose();
});

test("a failed required neighbor keeps a resident player square from satisfying login", async t => {
    t.mock.method(console, "warn", () => {});
    const mapManager = new MapManager({ square: [50, 50] }, {
        signal: new AbortController().signal,
        parallelism: 2,
        async readSquare(mx, mz) { return {square: [mx, mz]}; },
        async installSquare(key) {
            if (key === "49,50") throw new Error("GPU upload failed");
            mapManager.setMesh(key, {bytes: 0});
        },
        releaseMesh() {}, onDraw() {},
    });
    mapManager.update({x: 3208, z: 3208});
    assert.equal(await mapManager.initialWindowReady, false);
    assert.ok(mapManager.terrain.has("50,50"));
    mapManager.dispose();
});

test("moving inside the start square updates the near group while login is pending", async () => {
    const blocked = [];
    const release = Promise.withResolvers();
    const mapManager = new MapManager({ square: [50, 50] }, {
        signal: new AbortController().signal, parallelism: 2,
        async readSquare(mx, mz, required, signal) {
            if (mx === 49) {
                blocked.push(signal);
                await release.promise;
            }
            return {square: [mx, mz]};
        },
        installSquare(key) { mapManager.setMesh(key, {bytes: 0}); },
        releaseMesh() {}, onDraw() {},
    });
    mapManager.update({x: 3208, z: 3208});
    const previous = [...blocked];
    const revision = mapManager.gridRevision;
    mapManager.update({x: 3256, z: 3208});
    try {
        assert.ok(previous.length && previous.every(signal => !signal.aborted));
        assert.equal(mapManager.gridRevision, revision);
        assert.equal(await mapManager.initialWindowReady, true);
    } finally {
        release.resolve();
        mapManager.dispose();
    }
});

test("a draw-distance change republishes the current near group on the same streaming grid", async () => {
    const installStarted = Promise.withResolvers();
    const release = Promise.withResolvers();
    let eastInstalls = 0;
    const map = new MapManager(undefined, {
        clientState: {baseX: 3176, baseY: 3176},
        signal: new AbortController().signal, parallelism: 2,
        hasTerrain: (x, z) => z === 50 && (x === 50 || x === 51),
        async readSquare(x, z) { return {square: [x, z]}; },
        async installSquare(key, source, current, signal) {
            if (key === "51,50") {
                eastInstalls++;
                installStarted.resolve(signal);
                await release.promise;
            }
            if (current()) map.setMesh(key, {bytes: 0});
        },
        releaseMesh() {}, onDraw() {},
    });
    const update = distance => map.update({x: 3233, z: 3232}, false, 3233, 3232, distance);
    try {
        update(24);
        const signal = await installStarted.promise;
        const revision = map.gridRevision;
        assert.equal(map.isSceneReady(), false);
        update(20);
        assert.equal(map.gridRevision, revision);
        assert.equal(signal.aborted, false);
        assert.equal(await map.initialWindowReady, true);
        assert.deepEqual([...map.activeSquares.keys()], ["50,50"]);
        release.resolve();
        while (map.preparingWindow) await new Promise(resolve => setImmediate(resolve));
        assert.ok(map.terrain.has("51,50"));
        assert.equal(map.activeSquares.has("51,50"), false);
        update(24);
        while (map.preparingWindow) await new Promise(resolve => setImmediate(resolve));
        assert.equal(map.gridRevision, revision);
        assert.ok(map.activeSquares.has("51,50"));
        assert.equal(eastInstalls, 1);
    } finally {
        release.resolve();
        map.dispose();
    }
});

test("map worker errors retry and obsolete windows cancel deferred work", async t => {
    t.mock.method(console, "warn", () => {});
    let attempts = 0;
    const controller = new AbortController();
    assert.equal(await loadMap(async () => {
        if (!attempts++) throw new Error("Temporary worker failure");
        return "built";
    }, controller.signal), "built");
    assert.equal(attempts, 2);
    const pending = loadMap(async () => { throw new Error("Temporary worker failure"); }, controller.signal);
    await Promise.resolve();
    controller.abort();
    await assert.rejects(pending, {name: "AbortError"});
});

test("NPC passes visit installed active squares by camera distance within the player view", () => {
    const manager = new MapManager({square: [50, 50]}, {});
    manager.viewX = 3200;
    manager.viewZ = 3232;
    for (const x of [48, 49, 51]) {
        manager.activeSquares.set(x + ",50", {square: [x, 50]});
    }
    manager.squares = new Map(manager.activeSquares);
    manager.squares.set("50,49", {square: [50, 49]});
    for (const key of manager.squares.keys()) manager.terrain.set(key, {});
    assert.deepEqual(manager.collectRenderGridMapIds(3190, 3232), ["49,50", "50,50"]);
    assert.deepEqual(manager.collectRenderGridMapIds(3210, 3232), ["50,50", "49,50"]);
    assert.deepEqual(manager.collectRenderGridMapIds(3190, 3232, 3234, 3232), ["50,50", "51,50"]);
    manager.terrain.delete("49,50");
    assert.deepEqual(manager.collectRenderGridMapIds(3190, 3232), ["50,50"]);
});

test("the ordinary NPC render pass includes the fourth eight-tile zone and excludes the fifth", () => {
    for (const tile of [3168, 3295]) {
        assert.ok(isMapWithinRenderDistance([50, 50], tile, tile, 25));
    }
    for (const tile of [3167, 3296]) {
        assert.equal(isMapWithinRenderDistance([50, 50], 3200, tile, 25), false);
    }
});

test("a cache square without terrain does not block installation of neighboring land", async () => {
    const mapManager = new MapManager(undefined, {
        signal: new AbortController().signal,
        parallelism: 2,
        hasTerrain: (mx, mz) => mx === 49 && mz === 50,
        async readSquare(mx, mz) {
            assert.deepEqual([mx, mz], [49, 50]);
            return {square: [mx, mz]};
        },
        async installSquare(key) {
            mapManager.setMesh(key, {bytes: 0});
        },
        releaseMesh() {}, onDraw() {},
    });

    mapManager.update({x: 3208, z: 3232});
    assert.equal(await mapManager.initialWindowReady, true);
    assert.deepEqual([...mapManager.activeSquares.keys()], ["49,50"]);
    mapManager.dispose();
});

test("in-play transitions publish the near group before warming one offscreen square at a time", async () => {
    const start = { x: 3208, z: 3208 };
    const destination = { x: 65 * 64 + 8, z: 65 * 64 + 8 };
    const destinationNear = new Set(["64,64", "64,65", "65,64", "65,65"]);
    const secondStart = Promise.withResolvers();
    const nearPublished = Promise.withResolvers();
    const backgroundStarted = Promise.withResolvers();
    const nextBackgroundStarted = Promise.withResolvers();
    let returnPublished;
    const backgroundRequests = [];
    const installed = [];
    const mapManager = new MapManager(undefined, {
        signal: new AbortController().signal,
        parallelism: 2,
        hasTerrain: (mx, mz) => mx > 60 || (mx === 50 && mz === 50),
        async readSquare(mx, mz, required, signal) {
            const key = `${mx},${mz}`;
            if (mx > 60 && !destinationNear.has(key)) {
                const gate = Promise.withResolvers();
                backgroundRequests.push({ key, gate, signal });
                if (backgroundRequests.length === 1) backgroundStarted.resolve();
                if (backgroundRequests.length === 2) nextBackgroundStarted.resolve();
                const abort = () => gate.reject(signal.reason);
                signal.addEventListener("abort", abort, { once: true });
                try { await gate.promise; }
                finally { signal.removeEventListener("abort", abort); }
            }
            return { square: [mx, mz] };
        },
        async installSquare(key) {
            if (key === "65,65") secondStart.resolve();
            installed.push(key);
            mapManager.setMesh(key, {bytes: 0});
        },
        releaseMesh() {},
        onDraw() {
            if (!mapManager.isSceneReady()) return;
            if (mapManager.activeSquares.has("50,50")) returnPublished?.resolve();
            if (mapManager.activeSquares.has("65,65")) nearPublished.resolve();
        },
    });

    mapManager.update(start);
    assert.equal(await mapManager.initialWindowReady, true);
    mapManager.update(destination);
    await secondStart.promise;
    await nearPublished.promise;
    await backgroundStarted.promise;
    assert.deepEqual(new Set(mapManager.activeSquares.keys()), destinationNear);
    assert.equal(backgroundRequests.length, 1);

    backgroundRequests[0].gate.resolve();
    await nextBackgroundStarted.promise;
    assert.deepEqual(new Set(mapManager.activeSquares.keys()), destinationNear);
    assert.ok(mapManager.terrain.has(backgroundRequests[0].key));
    assert.equal(backgroundRequests.length, 2);
    assert.equal(installed.filter(key => destinationNear.has(key)).length, destinationNear.size);

    returnPublished = Promise.withResolvers();
    mapManager.update(start);
    assert.ok(backgroundRequests[1].signal.aborted);
    await returnPublished.promise;
    assert.deepEqual([...mapManager.activeSquares.keys()], ["50,50"]);
    mapManager.dispose();
    assert.ok(!mapManager.activeSquares.size);
});

test("world frame uses the fractional player centre and zero-padding geometry zones", async () => {
    const {prepareWorldFrame, updateMapStreaming} = await import("../web/render/render/frame/render.js");
    const {isGeometryMapVisible} = await import("../web/render/render/frame/render2.js");
    const manager = new MapManager(undefined, {});
    const host = {
        osrsClient: {renderDistance: 25}, playerPosUni: new Float32Array(2),
        getFrameRenderDistanceTiles: () => 25,
    };
    const gl = {
        COLOR_BUFFER_BIT: 1, DEPTH_BUFFER_BIT: 2,
        clearColor(...color) { assert.deepEqual(color, [0, 0, 0, 1]); },
        clear(mask) { assert.equal(mask, 3); },
    };
    const map = {id: 12850, x: 3200, z: 3200, bounds: {}};
    const grid = new Map([["50,50", map]]);
    for (const x of [3295.25, 3295.5]) {
        const frameDistance = updateMapStreaming(host, {x, z: 3200}, 3210, 3200, true);
        const {cullTile, renderDistance} = prepareWorldFrame(host, gl, frameDistance);
        manager.updateVisibleMaps(grid, grid, cullTile.x, cullTile.y, renderDistance, false, () => true);
        assert.equal(manager.visibleMaps.length, 1);
        assert.equal(isGeometryMapVisible(manager, map, cullTile, renderDistance), x < 3295.5);
    }
    const tile = {x: 3296, y: 3200};
    assert.ok(isGeometryMapVisible(manager, {...map, baseWorldX: 3208}, tile, 25));
    manager.worldEntityMapIds.add(map.id);
    assert.ok(isGeometryMapVisible(manager, map, tile, 25));
});

test("walking toward a preloading square promotes its pending read without restarting it", async () => {
    const preload = Promise.withResolvers();
    const finish = Promise.withResolvers();
    const published = Promise.withResolvers();
    let reads = 0;
    const manager = new MapManager(undefined, {
        signal: new AbortController().signal, parallelism: 2,
        hasTerrain: (x, z) => z === 50 && (x === 50 || x === 51),
        async readSquare(x, z, required, signal) {
            if (x === 51) {
                reads++;
                preload.resolve(signal);
                await finish.promise;
                signal.throwIfAborted();
            }
            return {square: [x,z]};
        },
        async installSquare(key) { manager.setMesh(key, {bytes: 0}); },
        releaseMesh() {},
        onDraw() {
            if (manager.activeSquares.has("51,50")) published.resolve();
        },
    });
    manager.update({x: 3230, z: 3232});
    const signal = await preload.promise;
    manager.update({x: 3231, z: 3232});
    assert.equal(signal.aborted, false);
    assert.equal(manager.activeSquares.has("51,50"), false);
    finish.resolve();
    await published.promise;
    assert.equal(reads, 1);
    assert.equal(manager.isSceneReady(), true);
    manager.dispose();
});

test("a warm walk reuses the whole prepared grid under cache pressure", async () => {
    const reads = [], installs = [], released = [];
    let revision = 0;
    const manager = new MapManager(undefined, {
        signal: new AbortController().signal, parallelism: 2,
        getLocRevision: key => key === "50,50" ? revision : 0,
        canReuseMap: (key, source, mesh) => source.locRevision === mesh.locRevision,
        async readSquare(x, z) {
            reads.push([x,z]);
            return {square: [x,z], locRevision: manager.getLocRevision(`${x},${z}`)};
        },
        async installSquare(key, source) {
            installs.push(key);
            manager.setMesh(key, {key, locRevision: source.locRevision, bytes: 18 * 1024 * 1024});
        },
        releaseMesh(mesh) { released.push(mesh.key); },
        onDraw() {},
    });
    async function move(x, refresh = false) {
        manager.update({x, z: 3208}, refresh);
        while (manager.preparingWindow) await new Promise(resolve => setImmediate(resolve));
        assert.ok(manager.isSceneReady());
    }
    await move(3208);
    const original = manager.terrain.get("50,50");
    for (const x of [3231, 3235, 3231, 3208]) await move(x);
    assert.equal(reads.length, 9);
    assert.equal(installs.length, 9);
    assert.deepEqual(released, []);
    assert.equal(manager.terrain.get("50,50"), original);
    revision++;
    await move(3208, true);
    assert.deepEqual(installs.slice(9), ["50,50"]);
    assert.equal(manager.terrain.get("50,50").locRevision, 1);
    await move(3264);
    assert.equal(manager.terrain.size, 9);
    assert.equal(manager.terrain.has("49,50"), false);
    manager.dispose();
});

test("newly visible borders refresh after resident squares are published", async () => {
    const {mapNeighbors, needsBorderUpdate} = await import("../web/render/render/streaming2.js");
    const started = Promise.withResolvers(), finish = Promise.withResolvers();
    const manager = new MapManager(undefined, {
        signal: new AbortController().signal, parallelism: 2, needsBorderUpdate,
        hasTerrain: (x,z) => z === 50 && (x === 50 || x === 51),
        async readSquare(x,z) { return {square:[x,z], locRevision:0}; },
        async installSquare(key, source) {
            if (manager.terrain.has(key)) {
                started.resolve(key);
                await finish.promise;
            }
            const borderRevisions = mapNeighbors(source.square, manager.recentSquares).map(s => s?.locRevision);
            manager.setMesh(key, {bytes: 1, borderRevisions});
        },
        releaseMesh() {}, onDraw() {},
    });
    manager.update({x:3208,z:3208});
    await manager.initialWindowReady;
    while (manager.preparingWindow) await new Promise(resolve => setImmediate(resolve));
    manager.update({x:3231,z:3208});
    assert.equal(await started.promise, "50,50");
    assert.ok(manager.isSceneReady());
    assert.equal(manager.activeSquares.size, 2);
    finish.resolve();
    while (manager.preparingWindow) await new Promise(resolve => setImmediate(resolve));
    assert.equal(manager.terrain.get("50,50").borderRevisions[0], 0);
    manager.dispose();
});

test("scene base keeps the grid on a round trip and moves it on a server rebuild", async () => {
    const clientState = {};
    handleInboundSync({type: "login_ok", buildBase: [3216, 3168]}, clientState);
    const reads = [], installs = [];
    const manager = new MapManager(undefined, {
        clientState, signal: new AbortController().signal, parallelism: 2,
        async readSquare(x, z) {
            reads.push([x, z]);
            return {square: [x, z]};
        },
        async installSquare(key) {
            installs.push(key);
            manager.setMesh(key, {key, bytes: 1024});
        },
        releaseMesh() {}, onDraw() {},
    });
    async function move(x) {
        manager.update({x, z: 3220.5}, false, 3240, 3220);
        while (manager.preparingWindow) await new Promise(resolve => setImmediate(resolve));
        assert.ok(manager.isSceneReady());
    }
    await move(3263.5);
    assert.deepEqual(reads[0], [51, 50]);
    assert.ok(manager.gridMapIdSet.has("52,50"));
    assert.equal(manager.gridMapIdSet.has("49,50"), false);
    const revision = manager.gridRevision;
    await move(3264.5);
    await move(3263.5);
    assert.equal(manager.gridRevision, revision);
    assert.equal(reads.length, 9);
    assert.equal(installs.length, 9);
    handleInboundSync({type: "tick", buildBase: [3208, 3168]}, clientState);
    await move(3263.5);
    assert.ok(manager.gridMapIdSet.has("49,50"));
    assert.equal(manager.gridMapIdSet.has("52,50"), false);
    assert.equal(reads.length, 12);
    handleInboundSync({type: "tick", buildBase: [4000, 3168]}, clientState);
    await move(3263.5);
    assert.deepEqual([manager.viewX, manager.viewZ], [4052, 3220]);
    handleInboundSync({type: "tick", buildBase: null}, clientState);
    await move(3263.5);
    assert.equal(manager.viewX, 3263.5);
    manager.dispose();
});

test("a retained offscreen read stays live without blocking a different approaching square", async () => {
    const started = Promise.withResolvers(), finish = Promise.withResolvers();
    const reads = [];
    const manager = new MapManager(undefined, {
        clientState: {baseX: 3176, baseY: 3176},
        signal: new AbortController().signal, parallelism: 2,
        hasTerrain: (x, z) => (z === 50 && x === 50) || (z === 51 && (x === 49 || x === 50)),
        async readSquare(x, z, required, signal) {
            reads.push([x, z]);
            if (x === 49) {
                started.resolve(signal);
                await finish.promise;
                signal.throwIfAborted();
            }
            return {square: [x, z]};
        },
        async installSquare(key) { manager.setMesh(key, {bytes: 0}); },
        releaseMesh() {}, onDraw() {},
    });
    // The camera favours the northwest diagonal. Walking north only brings
    // the northern square into range.
    manager.update({x: 3234, z: 3230}, false, 3190, 3240);
    await manager.initialWindowReady;
    const signal = await started.promise;
    try {
        manager.update({x: 3234, z: 3231});
        await new Promise(resolve => setImmediate(resolve));
        assert.equal(signal.aborted, false);
        assert.ok(manager.activeSquares.has("50,51"));
        finish.resolve();
        while (manager.preparingWindow) await new Promise(resolve => setImmediate(resolve));
        assert.ok(manager.terrain.has("49,51"));
        assert.deepEqual(reads, [[50,50], [49,51], [50,51]]);
    } finally {
        finish.resolve();
        manager.dispose();
    }
});

test("an anchored stock grid starts the authoritative scene-base square first", async () => {
    const installed = [];
    const manager = new MapManager(undefined, {
        signal: new AbortController().signal, parallelism: 1,
        clientState: {baseX: 3216, baseY: 3168},
        hasTerrain: (x,z) => (x === 50 || x === 51) && z === 50,
        async readSquare(x,z) { return {square: [x,z]}; },
        async installSquare(key) {
            installed.push(key);
            manager.setMesh(key, {bytes: 0});
        },
        releaseMesh() {}, onDraw() {},
    });
    manager.update({x: 3263.5, z: 3220.5});
    assert.equal(await manager.initialWindowReady, true);
    assert.deepEqual(installed, ["51,50", "50,50"]);
    manager.dispose();
});

test("a ready neighbor uploads while the player's square is building", async () => {
    const playerStarted = Promise.withResolvers();
    const releasePlayer = Promise.withResolvers();
    const neighborStarted = Promise.withResolvers();
    const installed = [];
    const manager = new MapManager(undefined, {
        signal: new AbortController().signal, parallelism: 2,
        hasTerrain: (x, z) => z === 50 && (x === 50 || x === 51),
        async readSquare(x, z) { return {square: [x, z]}; },
        async installSquare(key, source, current, signal, waitForPlayer) {
            if (key === "50,50") {
                playerStarted.resolve();
                await releasePlayer.promise;
            } else neighborStarted.resolve();
            await waitForPlayer;
            if (!current()) return;
            installed.push(key);
            manager.setMesh(key, {bytes: 0});
        },
        releaseMesh() {}, onDraw() {},
    });
    manager.update({x: 3263, z: 3220});
    try {
        await Promise.all([playerStarted.promise, neighborStarted.promise]);
        await new Promise(resolve => setImmediate(resolve));
        assert.deepEqual(installed, ["51,50"]);
        assert.equal(manager.activeSquares.size, 0, "the near grid still publishes together");
        manager.update({x: 3264, z: 3220});
        releasePlayer.resolve();
        assert.equal(await manager.initialWindowReady, true);
        assert.deepEqual(installed, ["51,50", "50,50"]);
        assert.equal(manager.isSquareDrawnAt(3264, 3220), true);
    } finally {
        releasePlayer.resolve();
        manager.dispose();
    }
});

test("the anchored draw footprint includes optional visible squares on both sides of the player", async () => {
    const optionalStarted = Promise.withResolvers();
    const finishOptional = Promise.withResolvers();
    const manager = new MapManager(undefined, {
        clientState: {baseX: 3176, baseY: 3176},
        client: {worldRenderer: {getFrameRenderDistanceTiles: () => 60}},
        signal: new AbortController().signal, parallelism: 2,
        hasTerrain: (x, z) => z === 50 && x >= 49 && x <= 51,
        async readSquare(x, z) { return {square: [x, z]}; },
        async installSquare(key) {
            if (key === "51,50") {
                optionalStarted.resolve();
                await finishOptional.promise;
            }
            manager.setMesh(key, {bytes: 0});
        },
        releaseMesh() {}, onDraw() {},
    });
    const move = x => manager.update({x, z: 3232.5}, false, x - 20, 3232.5);
    try {
        move(3220.5);
        await optionalStarted.promise;
        assert.equal(await manager.initialWindowReady, true);
        assert.equal(manager.targetMapKeys.has("51,50"), false);
        assert.equal(manager.activeSquares.has("51,50"), false);
        finishOptional.resolve();
        while (manager.preparingWindow) await new Promise(resolve => setImmediate(resolve));
        assert.deepEqual([...manager.activeSquares.keys()].sort(), ["49,50", "50,50", "51,50"]);
        move(3243.5);
        while (manager.preparingWindow) await new Promise(resolve => setImmediate(resolve));
        assert.equal(manager.targetMapKeys.has("49,50"), false);
        assert.deepEqual([...manager.activeSquares.keys()].sort(), ["49,50", "50,50", "51,50"]);
    } finally {
        finishOptional.resolve();
        manager.dispose();
    }
});

test("Low with a longer draw distance uses the TSPS square footprint budget", async t => {
    const lowEnd = MapManager.lowEnd;
    MapManager.lowEnd = true;
    t.after(() => { MapManager.lowEnd = lowEnd; });
    const manager = new MapManager(undefined, {
        client: {mapRadius: 2, worldRenderer: {getFrameRenderDistanceTiles: () => 90}},
        signal: new AbortController().signal, parallelism: 4,
        async readSquare(x, z) { return {square: [x, z]}; },
        async installSquare(key) { manager.setMesh(key, {bytes: 0}); },
        releaseMesh() {}, onDraw() {},
    });
    try {
        // At a square centre the view touches 25 maps. The old 16-square
        // retained-cache budget made Low fall back to a circular footprint.
        manager.update({x: 3232, z: 3232}, false, 3232, 3232);
        assert.equal(await manager.initialWindowReady, true);
        assert.equal(manager.getGridMapIdsSnapshot().length, 25);
        for (const key of ["48,48", "48,52", "52,48", "52,52"]) {
            assert.ok(manager.activeSquares.has(key), key);
        }
    } finally {
        manager.dispose();
    }
});
