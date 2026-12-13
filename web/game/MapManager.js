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

    constructor(center, { clientState, client = {}, signal, parallelism, readSquare, installSquare, releaseMesh, onDraw, hasTerrain = () => true, getLocRevision = () => 0,
        canReuseMap = () => true, needsBorderUpdate = () => false }) {
        this.clientState = clientState;
        this.client = client;
        this.signal = signal;
        this.parallelism = parallelism;
        this.readSquare = readSquare;
        this.hasTerrain = hasTerrain;
        this.getLocRevision = getLocRevision;
        this.installSquare = installSquare;
        this.canReuseMap = canReuseMap;
        this.needsBorderUpdate = needsBorderUpdate;
        this.releaseMesh = releaseMesh;
        this.onDraw = onDraw;
        this.squares = new Map(center ? [[center.square.join(","), center]] : []);
        this.activeSquares = this.squares;
        this.recentSquares = new Map(this.squares);
    }

    pendingLocReloads = new Map();
    loadingMapIds = new Map();
    visibleMaps = [];
    visibleMapCount = 0;
    terrain = new Map();
    terrainBytes = 0;
    targetMapKeys = new Set();
    visibleTargetKeys = new Set();
    activeViewKeys = new Set();
    visibleLoads = 0;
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

    isSquareDrawnAt(tileX, tileZ) {
        if (this.viewJumped || this.jumpedSinceUpdate(tileX, tileZ)) return false;
        const mx = getMapIndexFromTile(tileX), mz = getMapIndexFromTile(tileZ);
        if (!this.hasTerrain(mx, mz)) return true;
        const key = `${mx},${mz}`;
        return this.activeSquares.has(key) && this.terrain.has(key);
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
            if (!this.activeSquares.has(key) || !this.terrain.has(key)) return false;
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

    getGridMapIdsSnapshot() {
        return this.gridMapIds?.map(square => square.mapId) ?? [];
    }

    getMapForWorldTile(x, z) {
        return this.renderMeshes?.get(`${Math.floor(x / 64)},${Math.floor(z / 64)}`);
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

    trimSquareCache(active) {
        for (const key of this.recentSquares.keys()) {
            if (this.recentSquares.size <= MAX_RESIDENT_SQUARES && this.terrainBytes <= MAX_TERRAIN_BYTES) break;
            // Keep the entire streaming grid, including prepared offscreen maps.
            // Evicting a grid member here queues it again on the next step.
            if (active.has(key) || this.gridMapIdSet.has(key)) continue;
            this.recentSquares.delete(key);
            const mesh = this.terrain.get(key);
            if (!mesh) continue;
            this.releaseMesh(mesh);
            this.terrainBytes -= mesh.bytes;
            this.terrain.delete(key);
        }
    }

    cancelObsoleteSceneBuilds(required) {
        this.backgroundQueue = undefined;
        const key = this.preloadKey;
        if (required && key && !required.has(key) && this.gridMapIdSet.has(key) &&
            this.loadingMapIds.get(key)?.revision === this.getLocRevision(key)) {
            required.add(key);
        } else {
            this.preloadKey = undefined;
        }
        for (const [key, job] of this.loadingMapIds) {
            if (!job.border && required?.has(key) && job.revision === this.getLocRevision(key)) continue;
            job.controller.abort();
            this.loadingMapIds.delete(key);
        }
    }

    async loadMap(key, load, border = false) {
        const pending = this.loadingMapIds.get(key);
        if (pending) return pending.promise;
        const controller = new AbortController();
        const signal = AbortSignal.any([this.signal, controller.signal]);
        const job = {controller, border, revision: this.getLocRevision(key)};
        this.loadingMapIds.set(key, job);
        try {
            job.promise = load(signal);
            return await job.promise;
        } finally {
            if (this.loadingMapIds.get(key) === job) this.loadingMapIds.delete(key);
        }
    }

    async download(candidates, foreground = false) {
        const squares = await Promise.all(candidates.map(async ({mx, mz}) => {
            const key = `${mx},${mz}`;
            const existing = this.recentSquares.get(key);
            if (existing && (existing.locRevision ?? 0) === this.getLocRevision(key)) return existing;
            try {
                return await this.loadMap(key, async signal => {
                    const square = await this.readSquare(mx, mz, false, signal);
                    signal.throwIfAborted();
                    if (square) this.retainSquare(key, square);
                    return square;
                });
            } catch (error) {
                if (foreground || error.name === "AbortError") throw error;
                console.warn(`Map square ${key} could not be loaded`, error);
            }
        }));
        return new Map(squares.filter(Boolean).map(square => [square.square.join(","), square]));
    }

    installMap(key, source, border = false) {
        return this.loadMap(key, signal =>
            this.installSquare(key, source, () => !signal.aborted && !this.disposed, signal), border);
    }

    async buildWindow(incoming, visible, optional, current) {
        for (const [key, scene] of incoming) this.retainSquare(key, scene);
        this.squares = new Map([...this.activeSquares, ...incoming]);
        this.trimSquareCache(this.squares);
        // A resident map is already drawable. A newly available neighbour
        // can improve its border without blocking publication of the grid.
        const required = [];
        const borders = [];
        for (const [key, source] of incoming) {
            const mesh = this.terrain.get(key);
            if (!mesh || !this.canReuseMap(key, source, mesh)) required.push([key, source]);
            else if (this.needsBorderUpdate(source, mesh, incoming)) borders.push(key);
        }
        // The target grid already gives the near requests their TSPS priority.
        const queue = required.values();
        const builds = Array.from({ length: Math.min(this.parallelism, required.length) }, async () => {
            while (current()) {
                const { value, done } = queue.next();
                if (done) return;
                await this.installMap(...value);
                if (current()) this.onDraw();
            }
        });
        // Queue other in-view squares behind the near requests. Only the near
        // squares gate publication, and offscreen work follows that gate.
        void this.loadVisibleMaps(optional);
        const results = await Promise.allSettled(builds);
        const failed = results.find(result => result.status === "rejected");
        if (failed) throw failed.reason;
        if (!current()) return;
        for (const [key, source] of incoming) {
            if ((source.locRevision ?? 0) === this.getLocRevision(key)) continue;
            const refreshed = this.recentSquares.get(key);
            if (refreshed?.locRevision === this.getLocRevision(key)) incoming.set(key, refreshed);
        }
        for (const key of incoming.keys()) {
            if (!this.terrain.has(key)) throw new Error(`Map square ${key} finished without installed geometry.`);
        }
        this.gridTransitionPending = false;
        this.viewJumped = false;
        this.commitTargetGridAsActive(incoming, visible);
        this.onDraw();
        return borders;
    }

    commitTargetGridAsActive(incoming, visible) {
        this.activeViewKeys = new Set(visible.map(({mx, mz}) => `${mx},${mz}`));
        this.activeSquares = incoming;
        this.squares = incoming;
        for (const key of this.activeViewKeys) {
            const source = this.recentSquares.get(key), mesh = this.terrain.get(key);
            if (source && mesh && this.canReuseMap(key, source, mesh)) this.activeSquares.set(key, source);
        }
        this.trimSquareCache(this.activeSquares);
    }

    async loadVisibleMaps(squares) {
        this.visibleLoads++;
        try {
            await Promise.all(squares.map(async ({mx, mz}) => {
                const key = `${mx},${mz}`;
                // An offscreen preload can become visible while in flight.
                if (key === this.preloadKey) return;
                try {
                    const source = (await this.download([{mx, mz}])).get(key);
                    if (!source || this.disposed || !this.visibleTargetKeys.has(key)) return;
                    const mesh = this.terrain.get(key);
                    if (!mesh || !this.canReuseMap(key, source, mesh)) await this.installMap(key, source);
                    this.onDraw();
                } catch (error) {
                    if (error.name !== "AbortError") console.warn("Visible map failed", key, error);
                }
            }));
        } finally {
            this.visibleLoads--;
        }
    }

    get preparingWindow() {
        return this.preparingForeground || this.visibleLoads > 0 || this.backgroundLoading;
    }

    // TSPS MapManager.update allows one offscreen map alongside visible work.
    // A newer publication replaces the queue without restarting the active map.
    async preloadOffscreen() {
        if (this.backgroundLoading) return;
        this.backgroundLoading = true;
        try {
            while (this.backgroundQueue?.length && !this.disposed && !this.signal.aborted) {
                const square = this.backgroundQueue.shift();
                const key = `${square.mx},${square.mz}`;
                if (this.terrain.has(key)) continue;
                this.preloadKey = key;
                try {
                    const source = (await this.download([square])).get(key);
                    // Promotion transfers installation to the foreground group.
                    if (!source || this.preloadKey !== key || this.terrain.has(key)) continue;
                    await this.installMap(key, source);
                    if (this.preloadKey !== key) continue;
                    this.trimSquareCache(this.squares);
                    this.onDraw();
                } catch (error) {
                    if (error.name !== "AbortError") console.warn("Offscreen map failed", key, error);
                } finally {
                    this.preloadKey = undefined;
                }
            }
        } finally {
            this.backgroundLoading = false;
        }
    }

    async prepareWindows() {
        if (this.preparingForeground) return;
        this.preparingForeground = true;
        try {
            while (this.pendingWindow && !this.disposed && !this.signal.aborted) {
                const { mx, mz, key, request, foreground, visible, optional, background } = this.pendingWindow;
                this.pendingWindow = undefined;
                const current = () => !this.disposed && !this.signal.aborted && request === this.gridRevision;
                try {
                    const incoming = await this.download(foreground, true);
                    if (!current()) continue;
                    if (this.hasTerrain(mx, mz) && !incoming.has(key)) {
                        throw new Error(`The player's map square ${key} is unavailable.`);
                    }
                    this.targetMapKeys = new Set(incoming.keys());
                    const borders = await this.buildWindow(incoming, visible, optional, current);
                    if (!current()) continue;
                    this.initialWindow.resolve(this.isSceneReady());

                    for (const key of borders) {
                        if (!current()) break;
                        if (this.pendingLocReloads.has(key)) continue;
                        try {
                            await this.installMap(key, incoming.get(key), true);
                            if (current()) this.onDraw();
                        } catch (error) {
                            if (current()) console.warn("Map border refresh failed", error);
                        }
                    }

                    if (current()) {
                        this.backgroundQueue = background;
                        void this.preloadOffscreen();
                    }
                } catch (error) {
                    if (current()) {
                        this.trimSquareCache(this.squares);
                        this.windowKey = undefined;
                        this.initialWindow.resolve(false);
                        console.warn("Could not load neighboring map squares", error);
                    }
                }
            }
        } finally {
            this.preparingForeground = false;
        }
    }

    suspend() {
        for (const {controller} of this.pendingLocReloads.values()) controller.abort();
        this.pendingLocReloads.clear();
        this.gridRevision++;
        this.pendingWindow = undefined;
        this.gridMapIdSet.clear();
        this.visibleTargetKeys.clear();
        this.activeViewKeys.clear();
        this.windowKey = undefined;
        this.gridTransitionPending = false;
        this.viewJumped = false;
        this.cancelObsoleteSceneBuilds();
    }

    refreshGrid() {
        if (!this.lastUpdate || this.disposed) return;
        const {position, cameraX, cameraZ, distance} = this.lastUpdate;
        this.update(position, true, cameraX, cameraZ, distance);
    }

    update(next, refresh = false, cameraX, cameraZ, distance = this.client.worldRenderer?.getFrameRenderDistanceTiles?.()
        ?? this.client.renderDistance ?? MapManager.SCENE_READY_RANGE_TILES) {
        this.lastUpdate = {position: next, cameraX, cameraZ, distance};
        let {x, z} = next;
        const {baseX, baseY} = this.clientState ?? {};
        const anchored = Number.isFinite(baseX) && Number.isFinite(baseY) && baseX >= 0 && baseY >= 0;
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
        const viewRangeChanged = this.viewRangeTiles !== distance;
        this.usingSceneBaseStreaming = anchored;
        this.currentSceneBaseX = anchored ? baseX : -1;
        this.currentSceneBaseY = anchored ? baseY : -1;
        this.viewRangeTiles = distance;
        if (!refresh && !gridChanged && !viewRangeChanged && this.windowKey && x === this.viewX && z === this.viewZ) return;
        const jumped = this.gridRevision > 0 &&
            Math.max(Math.abs(x - this.viewX), Math.abs(z - this.viewZ)) > MapManager.VIEW_JUMP_TILES;
        this.viewX = x;
        this.viewZ = z;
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
                    grid.push({mx: i, mz: j, mapId,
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
        const candidates = this.gridMapIds;
        const foreground = [], visible = [], optional = [], background = [];
        for (const square of candidates) {
            if (!this.isMapInView(square.mapId)) {
                background.push(square);
                continue;
            }
            visible.push(square);
            (this.requiresFullDetail(square.mapId) ? foreground : optional).push(square);
        }
        const visibleTargetKeys = new Set(visible.map(({mx, mz}) => `${mx},${mz}`));
        const foregroundKey = foreground.map(square => square.mapId).sort((a, b) => a - b).join(",");
        if (!refresh && !gridChanged && this.windowKey && foregroundKey === this.foregroundKey &&
            visibleTargetKeys.size === this.visibleTargetKeys.size &&
            [...visibleTargetKeys].every(key => this.visibleTargetKeys.has(key))) {
            this.windowKey = key;
            if (jumped && this.gridTransitionPending) this.viewJumped = true;
            return;
        }
        this.viewJumped ||= jumped;
        this.gridTransitionPending = true;
        this.gridMapIdSet = new Set(candidates.map(({mx, mz}) => `${mx},${mz}`));
        this.foregroundKey = foregroundKey;
        this.visibleTargetKeys = visibleTargetKeys;
        this.windowKey = key;
        this.pendingWindow = { mx, mz, key, foreground, visible, optional, background, request: ++this.gridRevision };
        // Keep a preload that just came into view. The revision still guards
        // publication of the group, while each retained square can finish.
        this.cancelObsoleteSceneBuilds(refresh ? undefined : new Set(visibleTargetKeys));
        void this.prepareWindows();
    }

    async reloadLocGeometry(key, request, getVersion, install) {
        const square = this.terrain.get(key);
        if (!square || !this.squares.has(key)) {
            // An in-flight initial build may already have captured older loc data.
            if (this.targetMapKeys.has(key) || this.windowKey === key) this.refreshGrid();
            return;
        }

        const previous = this.pendingLocReloads.get(key);
        previous?.controller.abort();
        const controller = new AbortController();
        const group = previous && previous.group !== request.group ? "full" : request.group;
        const pending = {controller, group};
        this.pendingLocReloads.set(key, pending);
        const signal = AbortSignal.any([controller.signal, this.signal]);
        const current = () => !signal.aborted && !this.disposed && this.squares.has(key) &&
            this.terrain.get(key) === square && getVersion(key) === request.revision;
        try {
            const resident = this.recentSquares.get(key) ?? this.squares.get(key);
            const source = await install(key, resident, current, signal, square, group, this.getLocRevision(key));
            if (!current() || !source) return;
            this.retainSquare(key, source);
            this.squares.set(key, source);
            if (this.activeSquares.has(key)) this.activeSquares.set(key, source);
            this.onDraw();
        } catch (error) {
            if (current()) throw error;
        } finally {
            if (this.pendingLocReloads.get(key) === pending) this.pendingLocReloads.delete(key);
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
        this.activeSquares.clear();
        this.visibleMaps.length = this.visibleMapCount = 0;
    }

    dispose() {
        this.disposed = true;
        this.initialWindow.resolve(false);
        this.cancelObsoleteSceneBuilds();
        this.pendingWindow = undefined;
        for (const {controller} of this.pendingLocReloads.values()) controller.abort();
        this.pendingLocReloads.clear();
        for (const mesh of this.terrain.values()) this.releaseMesh(mesh);
        this.visibleMaps.length = this.visibleMapCount = 0;
        this.terrain.clear();
        this.gridMapIdSet.clear();
        this.recentSquares.clear();
        this.squares.clear();
        this.activeSquares.clear();
    }
}
