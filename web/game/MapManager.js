import { sceneryBuildOptions } from "../render/SceneryPolicy.js";
import { resolveMapLoadingPadding } from "../render/RenderDistancePolicy.js";
import { getMapIndexFromTile, getMapSquareId } from "../rs/map/MapFileIndex.js";

const MAX_RESIDENT_SQUARES = 16;
const MAX_TERRAIN_BYTES = 128 * 1024 * 1024;

const CHUNK_SIZE = 8;

// Instance destinations can have no terrain group in the ordinary map index.
export function hasLoginMapSquare(position, mapFileIndex) {
    return !mapFileIndex || mapFileIndex.getTerrainArchiveId(position.x >> 6, position.z >> 6) !== -1;
}

// MapManager.deferFailedMapLoad backs off transient worker failures per map.
export async function loadMap(request, signal) {
    let delay = 250;
    for (;;) {
        signal.throwIfAborted();
        try {
            return await request();
        } catch (error) {
            signal.throwIfAborted();
            if (error.name === "AbortError") throw error;
            globalThis.sceneProbe?.mark(signal, "retry", {delay});
            console.warn("Retrying map worker request", error);
            await new Promise((resolve, reject) => {
                const cancel = () => {
                    clearTimeout(timer);
                    reject(signal.reason);
                };
                const timer = setTimeout(() => {
                    signal.removeEventListener("abort", cancel);
                    resolve();
                }, delay);
                signal.addEventListener("abort", cancel, { once: true });
            });
            delay = Math.min(5000, delay * 2);
        }
    }
}

function getMapDistanceSq(x, z, mx, my) {
    const dx = Math.max(Math.abs(x - (mx * 64 + 32)) - 32, 0);
    const dz = Math.max(Math.abs(z - (my * 64 + 32)) - 32, 0);
    return dx * dx + dz * dz;
}

function countMapsWithinAxis(position, range, minMap, maxMap) {
    const first = Math.ceil((position - range) / 64) - 1;
    const last = Math.floor((position + range) / 64);
    return Math.max(0, Math.min(last, maxMap) - Math.max(first, minMap) + 1);
}

export class MapManager {
    static lowEnd = false;
    static LOW_END_RANGE_MARGIN_TILES = 16;
    static LOW_END_REBUILD_MOVE_TILES = 8;
    static SCENE_STREAM_SIZE_TILES = 104;
    static SCENE_STREAM_HALF_TILES = MapManager.SCENE_STREAM_SIZE_TILES >> 1;
    static SCENE_EXPANDED_STEP_TILES = 8;
    static SCENE_REBASE_MIN_LOCAL_TILE = 16;
    static MAX_MAP_X = 100;
    static MAX_MAP_Y = 200;

    static getSceneryPadding(renderDistance) {
        return Math.ceil(Math.max(0, renderDistance - MapManager.SCENE_REBASE_MIN_LOCAL_TILE) /
            MapManager.SCENE_EXPANDED_STEP_TILES);
    }

    static SCENE_READY_RANGE_TILES = 25;
    worldEntityMapIds = new Set();
    static VIEW_JUMP_TILES = 8;

    constructor(center, { clientState, client = {}, signal, parallelism = Infinity, readSquare, installSquare, releaseMesh, onDraw, hasTerrain = () => true, getLocRevision = () => 0,
        completedSquares = false, canReuseMap = () => true, needsBorderUpdate = () => false, pendingPlacementReload }) {
        this.clientState = clientState;
        this.client = client;
        this.signal = signal;
        this.parallelism = parallelism;
        this.readSquare = readSquare;
        this.hasTerrain = hasTerrain;
        this.getLocRevision = getLocRevision;
        this.installSquare = installSquare;
        this.completedSquares = completedSquares;
        this.canReuseMap = canReuseMap;
        this.needsBorderUpdate = needsBorderUpdate;
        this.pendingPlacementReload = pendingPlacementReload;
        this.releaseMesh = releaseMesh;
        this.onDraw = onDraw;
        this.squares = new Map(center ? [[center.square.join(","), center]] : []);
        this.activeSquares = this.squares;
        this.recentSquares = new Map(this.squares);
    }

    pendingLocReloads = new Map();
    deferredLocLoads = new Map();
    loadingMapIds = new Map();
    visibleMaps = [];
    visibleMapCount = 0;
    terrain = new Map();
    terrainBytes = 0;
    retainedScenery = new Set();
    targetMapKeys = new Set();
    activeViewKeys = new Set();
    invalidMapIds = new Set();
    mapLoadFailures = new Map();
    // TSPS's grid selection limit is independent of the retained mesh cache.
    maxResidentMaps = 128;
    gridMapIdSet = new Set();
    gridRevision = 0;
    currentSceneBaseX = -1;
    currentSceneBaseY = -1;
    viewRangeTiles = MapManager.SCENE_READY_RANGE_TILES;
    gridTransitionPending = false;
    viewJumped = false;
    initialWindow = Promise.withResolvers();
    initialWindowReady = this.initialWindow.promise;

    isSceneReady() {
        return !this.disposed && this.gridRevision > 0 && !this.gridTransitionPending &&
            this.isTargetGridReady();
    }

    isViewSquareReady() {
        return this.isSquareReadyAt(this.viewX, this.viewZ);
    }

    isSquareReadyAt(tileX, tileZ) {
        if (this.clientState?.inInstance) return this.client.worldRenderer?.instanceHost?.instance?.applied > 0;
        return this.isTargetGridReady() && this.isSquareDrawnAt(tileX, tileZ);
    }

    isSquareDrawnAt(tileX, tileZ) {
        if (this.viewJumped || this.jumpedSinceUpdate(tileX, tileZ)) return false;
        const mx = getMapIndexFromTile(tileX), mz = getMapIndexFromTile(tileZ);
        if (!this.hasTerrain(mx, mz)) return true;
        const key = `${mx},${mz}`;
        return this.invalidMapIds.has(key) || this.activeSquares.has(key) && this.terrain.has(key) && !this.terrain.get(key).farOnly;
    }

    jumpedSinceUpdate(tileX, tileZ) {
        if (this.gridRevision <= 0) return false;
        // The streaming update anchors a stale player position to the scene base.
        if (this.usingSceneBaseStreaming &&
            (tileX < this.currentSceneBaseX || tileZ < this.currentSceneBaseY ||
                tileX >= this.currentSceneBaseX + MapManager.SCENE_STREAM_SIZE_TILES ||
                tileZ >= this.currentSceneBaseY + MapManager.SCENE_STREAM_SIZE_TILES)) return false;
        return Math.max(Math.abs(tileX - this.viewX), Math.abs(tileZ - this.viewZ)) > MapManager.VIEW_JUMP_TILES;
    }

    isTargetGridReady() {
        for (const key of this.targetMapKeys) {
            if (!this.isTargetMapReady(key)) return false;
        }
        return true;
    }

    requiresFullDetail(mapId) {
        const range = this.viewRangeTiles;
        const readyRange = MapManager.SCENE_READY_RANGE_TILES;
        return this.isMapWithin(mapId, this.usingSceneBaseStreaming ? Math.min(range, readyRange) : range);
    }

    isMapInView(mapId) {
        return this.isMapWithin(mapId, this.viewRangeTiles);
    }

    isMapWithin(mapId, range, viewX = this.viewX, viewZ = this.viewZ) {
        if (range < 0) return true;
        const x = (mapId >> 8) * 64 + 32;
        const z = (mapId & 0xff) * 64 + 32;
        return Math.max(Math.abs(viewX - x) - 32, Math.abs(viewZ - z) - 32, 0) <=
            range + CHUNK_SIZE;
    }

    collectRenderGridMapIds(cameraX, cameraZ, playerX, playerZ, sources = this.activeSquares, meshes = this.terrain, renderDistance = MapManager.SCENE_READY_RANGE_TILES) {
        const visible = [];
        for (const [key, scene] of sources) {
            const [mx, mz] = scene.square;
            if (!meshes.has(key) || !this.isMapWithin(getMapSquareId(mx, mz), renderDistance, playerX, playerZ)) continue;
            const dx = Math.max(Math.abs(cameraX - (mx * 64 + 32)) - 32, 0);
            const dz = Math.max(Math.abs(cameraZ - (mz * 64 + 32)) - 32, 0);
            visible.push({key, distance: dx * dx + dz * dz});
        }
        return visible.sort((a, b) => a.distance - b.distance).map(square => square.key);
    }

    setStreamingPolicy(policy) {
        const old = this.streamingPolicy;
        this.policyChanged ||= old?.waitForVisible !== policy?.waitForVisible ||
            old?.concurrency !== policy?.concurrency || old?.preloadOffscreen !== policy?.preloadOffscreen ||
            old?.retainOffscreen !== policy?.retainOffscreen;
        this.streamingPolicy = policy;
    }

    isWaitingForFullScene() {
        return this.streamingPolicy?.waitForVisible === true && !this.clientState?.inInstance && !this.isTargetGridReady();
    }

    // Preserve the authoritative grid head within its tier. A camera-favoured
    // optional square must not gate the player's upload after a move.
    orderStream(key) {
        const near = [], visible = [], offscreen = [];
        for (const square of this.gridMapIds) {
            if (!this.isMapInView(square.mapId)) offscreen.push(square);
            else if (this.requiresFullDetail(square.mapId)) near.push(square);
            else visible.push(square);
        }
        if (near.length && near[0] !== this.gridMapIds[0]) {
            const player = near.findIndex(square => square.key === key);
            if (player > 0) near.unshift(...near.splice(player, 1));
        }
        this.foreground = [...near, ...visible];
        this.streamOrder = [...this.foreground, ...offscreen];
        this.nearKeys = new Set(near.map(square => square.key));
        this.visibleKeys = new Set(this.foreground.map(square => square.key));
        const required = this.streamingPolicy?.waitForVisible ? this.visibleKeys : this.nearKeys;
        this.gridTransitionPending ||= required.size !== this.targetMapKeys.size ||
            [...required].some(id => !this.targetMapKeys.has(id));
        this.targetMapKeys = new Set(required);
    }

    streamPriority(key) {
        if (this.foreground?.[0]?.key === key) return "head";
        if (this.nearKeys?.has(key)) return "near";
        if (this.targetMapKeys.has(key)) return "requiredVisible";
        if (this.visibleKeys?.has(key)) return "optional";
        if (this.retainedScenery.has(key)) return "retained";
        return "offscreen";
    }

    getGridMapIdsSnapshot() {
        return this.streamOrder?.map(square => square.mapId) ?? [];
    }

    getMapForWorldTile(x, z) {
        const mesh = this.renderMeshes?.get(`${Math.floor(x / 64)},${Math.floor(z / 64)}`);
        return mesh?.farOnly ? undefined : mesh;
    }

    updateVisibleMaps(sources, meshes, playerX, playerZ, renderDistance, inInstance, isInFrustum) {
        this.renderMeshes = meshes;
        this.visibleMapCount = 0;
        for (const [key, map] of meshes) {
            if (!sources.has(key)) continue;
            if (!inInstance && !this.worldEntityMapIds.has(map.id) &&
                !this.isMapWithin(map.id, renderDistance, playerX, playerZ)) continue;
            if (map.bounds && isInFrustum(map)) this.visibleMaps[this.visibleMapCount++] = map;
        }
        this.visibleMaps.length = this.visibleMapCount;
    }

    retainSquare(key, square) {
        this.recentSquares.delete(key);
        this.recentSquares.set(key, square);
    }

    removeSquare(key, reason) {
        const mesh = this.terrain.get(key);
        globalThis.sceneProbe?.event("evict", {key, reason, retained: this.retainedScenery.has(key), bytes: mesh?.bytes});
        if (mesh) globalThis.sceneProbe?.removed?.(mesh);
        this.retainedScenery.delete(key);
        this.recentSquares.delete(key);
        this.pendingLocReloads.get(key)?.controller.abort();
        if (!mesh) return;
        this.releaseMesh(mesh);
        this.terrainBytes -= mesh.bytes;
        this.terrain.delete(key);
    }

    retainReadyScenery(outgoing) {
        const capacity = Math.max(0, this.maxResidentMaps - this.gridMapIdSet.size - this.worldEntityMapIds.size);
        const candidates = [];
        for (const key of new Set([...this.retainedScenery, ...outgoing])) {
            if (this.gridMapIdSet.has(key) || !this.terrain.has(key) || !this.isTargetMapReady(key)) continue;
            const [x, z] = key.split(",").map(Number);
            if (!this.worldEntityMapIds.has(getMapSquareId(x, z))) {
                candidates.push({key, distance: getMapDistanceSq(this.viewX, this.viewZ, x, z)});
            }
        }
        candidates.sort((a, b) => a.distance - b.distance);
        this.retainedScenery = new Set(candidates.slice(0, capacity).map(row => row.key));
    }

    releaseRetainedScenery() {
        for (const key of this.retainedScenery) {
            if (this.gridMapIdSet.has(key) || this.activeSquares.has(key)) continue;
            if (!this.worldEntityMapIds.has(getMapSquareId(...key.split(",").map(Number)))) this.removeSquare(key, "expiry");
        }
        this.retainedScenery.clear();
    }

    pruneOutsideGrid() {
        if (this.clientState?.inInstance) return;
        for (const key of this.recentSquares.keys()) {
            if (this.retainedScenery.has(key) || this.activeSquares.has(key)) continue;
            const outside = !this.gridMapIdSet.has(key);
            if (!outside && (this.streamingPolicy?.retainOffscreen !== false || this.visibleKeys.has(key))) continue;
            if (!this.worldEntityMapIds.has(getMapSquareId(...key.split(",").map(Number)))) {
                this.removeSquare(key, outside ? "grid" : "trim");
            }
        }
    }

    trimSquareCache(active) {
        for (const key of this.recentSquares.keys()) {
            if (this.recentSquares.size <= MAX_RESIDENT_SQUARES && this.terrainBytes <= MAX_TERRAIN_BYTES) break;
            // Keep the entire streaming grid, including prepared offscreen maps.
            // Evicting a grid member here queues it again on the next step.
            if (active.has(key) || this.gridMapIdSet.has(key)) continue;
            if (this.worldEntityMapIds.size && this.worldEntityMapIds.has(getMapSquareId(...key.split(",").map(Number)))) continue;
            this.removeSquare(key, this.terrainBytes > MAX_TERRAIN_BYTES ? "bytes" : "capacity");
        }
    }

    cancelObsoleteSceneBuilds(required) {
        for (const key of this.mapLoadFailures.keys()) {
            if (!required?.has(key)) this.clearMapFailure(key);
        }
        for (const [key, job] of this.loadingMapIds) {
            if (!job.border && required?.has(key) && job.revision === this.getLocRevision(key)) continue;
            job.controller.abort();
            this.loadingMapIds.delete(key);
        }
    }

    isTargetMapReady(key) {
        if (this.invalidMapIds.has(key)) return true;
        const source = this.recentSquares.get(key) ?? this.activeSquares.get(key);
        const mesh = this.terrain.get(key);
        return !!(source && mesh && !(mesh.farOnly && this.nearKeys?.has(key)) &&
            (source.locRevision ?? 0) === this.getLocRevision(key) &&
            this.canReuseMap(key, source, mesh));
    }

    isStreamMapReady(mapId) {
        const key = `${mapId >> 8},${mapId & 0xff}`;
        return this.isTargetMapReady(key);
    }

    wantsFar({mx, mz, key, mapId}, margin = 0) {
        return this.completedSquares && !this.clientState?.inInstance && !this.lastUpdate?.position.streamAroundPlayer &&
            !this.nearKeys?.has(key) &&
            !this.worldEntityMapIds.has(mapId) && sceneryBuildOptions(this.client, mx, mz, margin).farOnly;
    }

    loadMap(square, border = false, first = false, changeDetail = false, refresh = false) {
        const {mx, mz, key} = square;
        const pending = this.loadingMapIds.get(key);
        if (pending?.farOnly && !this.wantsFar(square)) {
            this.loadingMapIds.delete(key);
            pending.controller.abort();
        }
        // Give a newly prioritized square a worker slot if an existing job
        // already reached the upload gate and is waiting for that square.
        if (changeDetail && !this.visibleKeys.has(key) && !this.canPreloadOffscreen()) return false;
        const limit = Math.min(this.parallelism, this.streamingPolicy?.concurrency ?? Infinity);
        const hasSlot = this.loadingMapIds.size < limit || (first &&
            [...this.loadingMapIds.values()].filter(job => !job.waitingForUpload).length < limit);
        if (this.loadingMapIds.has(key) || this.pendingLocReloads.has(key) || !hasSlot ||
            (!border && !changeDetail && this.isTargetMapReady(key)) ||
            Date.now() < (this.mapLoadFailures.get(key)?.retryAfter ?? 0)) return false;
        const farOnly = !border && this.wantsFar(square);
        const existing = this.terrain.get(key);
        // Admission only. The old placement revision must still gate readiness.
        if (existing && !existing.farOnly && !farOnly && !border && !changeDetail && !refresh &&
            this.completedSquares && !this.clientState?.inInstance && !this.lastUpdate?.position.streamAroundPlayer &&
            !this.worldEntityMapIds.has(square.mapId) && !this.mapLoadFailures.has(key) && this.hasTerrain(mx, mz)) {
            const source = this.recentSquares.get(key);
            const request = source && (!this.activeSquares.has(key) || this.activeSquares.get(key) === source) &&
                this.pendingPlacementReload?.(key, source, existing);
            if (request) {
                if (this.deferredLocLoads.get(key) !== request) {
                    this.deferredLocLoads.set(key, request);
                    globalThis.sceneProbe?.count("stream.deferred." + request.group);
                }
                return false;
            }
        }
        this.deferredLocLoads.delete(key);
        const detail = existing && !!existing.farOnly !== farOnly ? (farOnly ? "downgrade" : "promotion") : undefined;
        const controller = new AbortController();
        const signal = AbortSignal.any([this.signal, controller.signal]);
        const job = {controller, border, farOnly, detail, revision: this.getLocRevision(key)};
        this.loadingMapIds.set(key, job);
        globalThis.sceneProbe?.request(this, key, signal, job, border ? "border" : "stream");
        void this.loadMapSquare(mx, mz, key, signal, job);
        return true;
    }

    async loadMapSquare(mx, mz, key, signal, job) {
        const current = () => !signal.aborted && !this.disposed && this.loadingMapIds.get(key) === job;
        try {
            let source = this.recentSquares.get(key);
            globalThis.sceneProbe?.mark(signal, "recent", {outcome: !source ? "miss" : (source.locRevision ?? 0) === job.revision ? "hit" : "stale"});
            if (this.completedSquares && !job.border && this.hasTerrain(mx, mz)) {
                // A request descriptor is never published as a resident square.
                source = {pendingBuild: true, farOnly: job.farOnly, downgrade: job.detail === "downgrade", square: [mx, mz], locRevision: job.revision};
            } else if (!source || (source.locRevision ?? 0) !== job.revision) {
                source = await this.readSquare(mx, mz, false, signal);
                if (!current()) return;
                if (!source) {
                    if (this.windowKey === key) throw new Error(`The player's map square ${key} is unavailable.`);
                    globalThis.sceneProbe?.mark(signal, "terminal", {reason: "missing"});
                    this.invalidMapIds.add(key);
                    this.clearMapFailure(key);
                    return;
                }
                this.retainSquare(key, source);
            }
            await this.installSquare(key, source, current, signal, undefined, () => {
                if (!current()) return;
                job.waitingForUpload = true;
                this.updateMapLoads();
            });
            if (!current()) return;
            if (!this.terrain.has(key)) throw new Error(`Map square ${key} finished without installed geometry.`);
            this.clearMapFailure(key);
            globalThis.sceneProbe?.mark(signal, "terminal", {reason: "ready"});
        } catch (error) {
            if (current()) {
                globalThis.sceneProbe?.mark(signal, "terminal", {reason: "deferred"});
                this.deferFailedMapLoad(key, error);
            }
        } finally {
            if (current()) {
                this.loadingMapIds.delete(key);
                this.trimSquareCache(this.activeSquares);
                this.updateMapLoads();
                this.onDraw();
            } else globalThis.sceneProbe?.mark(signal, "terminal", {reason: signal.aborted ? "aborted" : "obsolete"});
        }
    }

    clearMapFailure(key) {
        const failure = this.mapLoadFailures.get(key);
        if (!failure) return;
        clearTimeout(failure.timer);
        this.mapLoadFailures.delete(key);
    }

    deferFailedMapLoad(key, error) {
        const failures = Math.min(6, (this.mapLoadFailures.get(key)?.failures ?? 0) + 1);
        const delay = Math.min(5000, 250 * 2 ** (failures - 1));
        this.clearMapFailure(key);
        const failure = {failures, retryAfter: Date.now() + delay};
        this.mapLoadFailures.set(key, failure);
        console.warn("Map square failed", key, error);
        failure.timer = setTimeout(() => {
            failure.timer = undefined;
            if (!this.disposed && !this.signal.aborted && this.mapLoadFailures.get(key) === failure) {
                this.updateMapLoads();
                this.onDraw();
            }
        }, delay);
    }

    commitTargetGridAsActive() {
        this.activeViewKeys = new Set(this.gridMapIds.filter(square => this.isMapInView(square.mapId)).map(square => square.key));
        this.activeSquares = new Map();
        this.squares = this.activeSquares;
        for (const key of this.activeViewKeys) {
            if (this.isTargetMapReady(key) && this.terrain.has(key)) {
                this.activeSquares.set(key, this.recentSquares.get(key));
            }
        }
        this.pruneOutsideGrid();
        this.trimSquareCache(this.activeSquares);
    }

    canPreloadOffscreen() {
        if (this.gridTransitionPending || this.streamingPolicy?.preloadOffscreen === false ||
            this.streamingPolicy?.retainOffscreen === false) return false;
        // Include jobs admitted when their square was still visible.
        for (const key of this.loadingMapIds.keys()) {
            if (this.gridMapIdSet.has(key) && !this.visibleKeys.has(key)) return false;
        }
        return true;
    }

    updateMapLoads(refresh = false) {
        if (!this.windowKey || this.disposed || this.signal.aborted) return;
        for (const square of this.foreground) {
            this.loadMap(square, false, square === this.foreground[0], false, refresh);
        }

        if (!this.isTargetGridReady()) {
            const required = [...this.targetMapKeys];
            if (required.some(key => this.mapLoadFailures.has(key)) &&
                required.every(key => this.isTargetMapReady(key) || this.mapLoadFailures.has(key))) {
                this.initialWindow.resolve(false);
            }
            return;
        }

        this.viewJumped = false;
        if (this.gridTransitionPending) {
            this.gridTransitionPending = false;
            this.commitTargetGridAsActive();
            globalThis.sceneProbe?.publish(this);
            this.initialWindow.resolve(true);
            this.onDraw();
        }

        if (this.streamingPolicy?.retainOffscreen === false) this.pruneOutsideGrid();

        // Legacy scene exports can still need geometry refreshed as neighbors
        // arrive. It uses the same slots and never gates scene publication.
        for (const square of this.gridMapIds) {
            const {key} = square;
            const source = this.activeSquares.get(key);
            const mesh = this.terrain.get(key);
            if (source && mesh && !this.pendingLocReloads.has(key) &&
                this.needsBorderUpdate(source, mesh, this.activeSquares)) this.loadMap(square, true);
        }

        if (!this.canPreloadOffscreen()) return;
        for (const square of this.gridMapIds) {
            if (!this.isMapInView(square.mapId) && this.loadMap(square, false, false, false, refresh)) return;
        }
    }

    get preparingWindow() {
        return this.loadingMapIds.size > 0;
    }

    suspend() {
        globalThis.sceneProbe?.close(this, "suspended");
        for (const {controller} of this.pendingLocReloads.values()) controller.abort();
        this.pendingLocReloads.clear();
        this.deferredLocLoads.clear();
        this.releaseRetainedScenery();
        this.gridFocus = undefined;
        this.gridRevision++;
        this.gridMapIdSet.clear();
        this.targetMapKeys.clear();
        this.activeViewKeys.clear();
        this.windowKey = undefined;
        this.gridTransitionPending = false;
        this.viewJumped = false;
        this.cancelObsoleteSceneBuilds();
    }

    refreshGrid(key) {
        if (key !== undefined) {
            // Only this snapshot went stale. Keep every compatible neighbour,
            // including partially prepared GPU buffers and affinity-bound jobs.
            const job = this.loadingMapIds.get(key);
            if (job) {
                this.loadingMapIds.delete(key);
                job.controller.abort();
            }
            if (this.gridMapIdSet.has(key)) queueMicrotask(() => this.updateMapLoads());
            return;
        }
        if (!this.lastUpdate || this.disposed) return;
        const {position, cameraX, cameraZ, distance} = this.lastUpdate;
        this.update(position, true, cameraX, cameraZ, distance);
    }

    update(next, refresh = false, cameraX, cameraZ, distance = this.client.worldRenderer?.getFrameRenderDistanceTiles?.()
        ?? this.client.renderDistance ?? MapManager.SCENE_READY_RANGE_TILES, retainReducedSceneryUntil) {
        this.lastUpdate = {position: next, cameraX, cameraZ, distance};
        let {x, z} = next;
        const {baseX, baseY} = this.clientState ?? {};
        const anchored = !next.streamAroundPlayer && Number.isFinite(baseX) && Number.isFinite(baseY) && baseX >= 0 && baseY >= 0;
        const size = MapManager.SCENE_STREAM_SIZE_TILES;
        const centerX = baseX + MapManager.SCENE_STREAM_HALF_TILES;
        const centerZ = baseY + MapManager.SCENE_STREAM_HALF_TILES;
        if (anchored && (x < baseX || z < baseY || x >= baseX + size || z >= baseY + size)) {
            x = centerX;
            z = centerZ;
        }
        const padding = resolveMapLoadingPadding(this.client, MapManager.getSceneryPadding(distance));
        const radius = Math.max(this.client.mapRadius ?? 1, Math.ceil((distance + 32) / 64));
        const mx = getMapIndexFromTile(x), mz = getMapIndexFromTile(z);
        const key = `${mx},${mz}`;
        const focus = anchored ? `base:${baseX},${baseY},${padding}` : `map:${key},${radius}`;
        const cullRange = MapManager.lowEnd ? distance + MapManager.LOW_END_RANGE_MARGIN_TILES : -1;
        const residentMapBudget = Math.max(0, this.maxResidentMaps - this.worldEntityMapIds.size);
        const rangeStale = cullRange !== this.rangeBuiltTiles ||
            (cullRange >= 0 && (residentMapBudget !== this.rangeBuiltMapBudget ||
                Math.max(Math.abs(x - this.rangeBuiltX), Math.abs(z - this.rangeBuiltZ)) >
                    MapManager.LOW_END_REBUILD_MOVE_TILES));
        const gridChanged = focus !== this.gridFocus || rangeStale;
        const sameFocus = this.windowKey && this.usingSceneBaseStreaming === anchored && (anchored ?
            baseX === this.currentSceneBaseX && baseY === this.currentSceneBaseY : key === this.windowKey);
        const retain = sameFocus && !MapManager.lowEnd && this.streamingPolicy?.retainOffscreen !== false &&
            retainReducedSceneryUntil !== undefined && performance.now() < retainReducedSceneryUntil;
        if (!retain && this.retainedScenery.size) this.releaseRetainedScenery();
        const outgoing = retain && gridChanged && distance < this.viewRangeTiles ? this.gridMapIdSet : [];
        const viewRangeChanged = this.viewRangeTiles !== distance;
        this.usingSceneBaseStreaming = anchored;
        this.currentSceneBaseX = anchored ? baseX : -1;
        this.currentSceneBaseY = anchored ? baseY : -1;
        this.viewRangeTiles = distance;
        if (!refresh && !this.policyChanged && !gridChanged && !viewRangeChanged && this.windowKey && x === this.viewX && z === this.viewZ) return;
        const jumped = this.gridRevision > 0 &&
            Math.max(Math.abs(x - this.viewX), Math.abs(z - this.viewZ)) > MapManager.VIEW_JUMP_TILES;
        this.viewX = x;
        this.viewZ = z;
        if (gridChanged) this.gridRevision++;
        if (gridChanged || refresh) {
            const expanded = padding * MapManager.SCENE_EXPANDED_STEP_TILES;
            const minX = anchored ? Math.floor((baseX - expanded) / 64) : mx - radius;
            const maxX = anchored ? Math.floor((baseX + size - 1 + expanded) / 64) : mx + radius;
            const minY = anchored ? Math.floor((baseY - expanded) / 64) : mz - radius;
            const maxY = anchored ? Math.floor((baseY + size - 1 + expanded) / 64) : mz + radius;
            this.rangeBuiltX = x;
            this.rangeBuiltZ = z;
            this.rangeBuiltTiles = cullRange;
            this.rangeBuiltMapBudget = residentMapBudget;
            const footprint = distance + CHUNK_SIZE;
            const useSquareFootprint = cullRange >= 0 &&
                countMapsWithinAxis(x, footprint, Math.max(0, minX), Math.min(maxX, MapManager.MAX_MAP_X - 1)) *
                countMapsWithinAxis(z, footprint, Math.max(0, minY), Math.min(maxY, MapManager.MAX_MAP_Y - 1)) <=
                    residentMapBudget;
            const playerMapId = getMapSquareId(mx, mz);
            const grid = [];
            for (let i = Math.max(0, minX); i <= maxX && i < MapManager.MAX_MAP_X; i++) {
                for (let j = Math.max(0, minY); j <= maxY && j < MapManager.MAX_MAP_Y; j++) {
                    if (!this.hasTerrain(i, j)) continue;
                    const mapId = getMapSquareId(i, j);
                    if (cullRange >= 0 && mapId !== playerMapId &&
                        (useSquareFootprint ? !this.isMapWithin(mapId, distance) :
                            getMapDistanceSq(x, z, i, j) > cullRange ** 2)) continue;
                    grid.push({mx: i, mz: j, mapId, key: `${i},${j}`,
                        distance: getMapDistanceSq(cameraX ?? x, cameraZ ?? z, i, j)});
                }
            }
            grid.sort((a, b) => a.distance - b.distance);
            const priority = anchored && cullRange < 0
                ? getMapSquareId(Math.floor(centerX / 64), Math.floor(centerZ / 64)) : playerMapId;
            const index = grid.findIndex(square => square.mapId === priority);
            if (index > 0) [grid[0], grid[index]] = [grid[index], grid[0]];
            this.gridFocus = focus;
            this.gridMapIds = grid;
        }
        this.policyChanged = false;
        this.orderStream(key);
        const visible = this.foreground;
        this.viewJumped ||= jumped;
        this.gridTransitionPending ||= gridChanged || refresh || visible.length !== this.activeViewKeys.size ||
            visible.some(square => !this.activeViewKeys.has(square.key));
        this.gridMapIdSet = new Set(this.gridMapIds.map(square => square.key));
        if (retain && (gridChanged || this.retainedScenery.size)) this.retainReadyScenery(outgoing);
        this.windowKey = key;
        if (refresh) this.invalidMapIds.clear();
        globalThis.sceneProbe?.grid(this, refresh);
        if (gridChanged || refresh) this.cancelObsoleteSceneBuilds(refresh ? undefined : this.gridMapIdSet);
        this.updateMapLoads(refresh);
    }

    resumeDeferredLocLoads() {
        if (!this.deferredLocLoads.size) return;
        globalThis.sceneProbe?.count("stream.deferred.unclaimed", this.deferredLocLoads.size);
        this.deferredLocLoads.clear();
        this.updateMapLoads();
    }

    async reloadLocGeometry(key, request, getVersion, install) {
        const deferred = this.deferredLocLoads.delete(key);
        const square = this.terrain.get(key);
        if (square?.farOnly) {
            // A horizon has neither door buffers nor interactive loc tables.
            // Rebuild from current inputs and leave the old mesh live until swap.
            this.refreshGrid(key);
            return;
        }
        if (this.loadingMapIds.get(key)?.farOnly) this.refreshGrid(key);
        if (!square || !this.recentSquares.has(key)) {
            // An in-flight initial build may already have captured older loc data.
            if (this.gridMapIdSet.has(key)) this.refreshGrid(key);
            return;
        }

        const previous = this.pendingLocReloads.get(key);
        previous?.controller.abort();
        const controller = new AbortController();
        const group = previous && previous.group !== request.group ? "full" : request.group;
        const pending = {controller, group};
        if (deferred || previous?.deferred) pending.deferred = request;
        if (previous) previous.deferred = undefined;
        this.pendingLocReloads.set(key, pending);
        const signal = AbortSignal.any([controller.signal, this.signal]);
        if (globalThis.sceneProbe) {
            pending.groups = (previous?.groups ?? 0) | (request.groups ?? 0);
            globalThis.sceneProbe.request(this, key, signal, pending, pending.groups === 3 ? "mixed" : group);
        }
        const resident = this.recentSquares.get(key);
        const current = () => !signal.aborted && !this.disposed && this.pendingLocReloads.get(key) === pending &&
            this.recentSquares.get(key) === resident && this.terrain.get(key) === square && getVersion(key) === request.revision;
        try {
            const source = await install(key, resident, current, signal, square, group, this.getLocRevision(key));
            if (!current() || !source) {
                globalThis.sceneProbe?.mark(signal, "terminal", {reason: signal.aborted ? "aborted" : "obsolete"});
                return false;
            }
            this.retainSquare(key, source);
            if (this.activeSquares.has(key)) this.activeSquares.set(key, source);
            globalThis.sceneProbe?.mark(signal, "terminal", {reason: "updated"});
            this.onDraw();
        } catch (error) {
            globalThis.sceneProbe?.mark(signal, "terminal", {reason: signal.aborted ? "aborted" : "failure"});
            if (current()) {
                // A deferred stream will retry in finally. Veto the batch without
                // also resetting the entire grid and cancelling that retry.
                if (!pending.deferred || !this.gridMapIdSet.has(key)) throw error;
                console.warn("Could not refresh loc geometry", error);
            }
            return false;
        } finally {
            if (this.pendingLocReloads.get(key) === pending ||
                (pending.deferred && !this.pendingLocReloads.has(key) && !this.disposed && this.windowKey)) {
                this.pendingLocReloads.delete(key);
                if (pending.deferred && globalThis.sceneProbe) {
                    globalThis.sceneProbe.count(this.isTargetMapReady(key) ? "stream.deferred.ready" : "stream.deferred.recheck");
                }
                if (pending.deferred || this.gridTransitionPending) this.updateMapLoads();
            }
        }
    }

    setMesh(key, mesh) {
        const existing = this.terrain.get(key);
        if (existing) this.releaseMesh(existing, mesh);
        this.terrainBytes += mesh.bytes - (existing?.bytes ?? 0);
        this.terrain.set(key, mesh);
        const source = this.recentSquares.get(key);
        if (source && this.activeViewKeys.has(key)) this.activeSquares.set(key, source);
    }

    addMeshBytes(key, mesh, bytes) {
        if (this.terrain.get(key) !== mesh) return;
        mesh.bytes += bytes;
        this.terrainBytes += bytes;
        this.trimSquareCache(this.squares);
    }

    clearMaps() {
        this.suspend();
        for (const mesh of this.terrain.values()) this.releaseMesh(mesh);
        this.terrain.clear();
        this.terrainBytes = 0;
        this.recentSquares.clear();
        this.activeSquares.clear();
        this.visibleMaps.length = this.visibleMapCount = 0;
    }

    dispose() {
        this.disposed = true;
        this.initialWindow.resolve(false);
        this.cancelObsoleteSceneBuilds();
        for (const {controller} of this.pendingLocReloads.values()) controller.abort();
        this.pendingLocReloads.clear();
        this.deferredLocLoads.clear();
        for (const mesh of this.terrain.values()) this.releaseMesh(mesh);
        this.visibleMaps.length = this.visibleMapCount = 0;
        this.terrain.clear();
        this.terrainBytes = 0;
        this.retainedScenery.clear();
        this.gridMapIdSet.clear();
        this.recentSquares.clear();
        this.squares.clear();
        this.activeSquares.clear();
    }
}
