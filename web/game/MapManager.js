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

function windowSquares(x, z) {
    const mx = getMapIndexFromTile(x), mz = getMapIndexFromTile(z);
    const candidates = [];
    for (let dx = -1; dx <= 1; dx++) {
        for (let dz = -1; dz <= 1; dz++) {
            const sx = mx + dx, sz = mz + dz;
            const distance = Math.max(Math.abs(x - (sx * 64 + 32)) - 32,
                Math.abs(z - (sz * 64 + 32)) - 32, 0);
            candidates.push({ mapId: getMapSquareId(sx, sz), mx: sx, mz: sz, distance, offset: Math.hypot(dx, dz) });
        }
    }
    return candidates.sort((a, b) => a.distance - b.distance || a.offset - b.offset);
}

export class MapManager {
    static SCENE_READY_RANGE_TILES = 25;
    worldEntityMapIds = new Set();
    static VIEW_JUMP_TILES = 8;

    constructor(center, { signal, parallelism, readSquare, installSquare, releaseMesh, onDraw, hasTerrain = () => true, getLocRevision = () => 0,
        canReuseMap = () => true, needsBorderUpdate = () => false }) {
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
    gridMapIdSet = new Set();
    gridRevision = 0;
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
        return this.gridRevision > 0 &&
            Math.max(Math.abs(tileX - this.viewX), Math.abs(tileZ - this.viewZ)) > MapManager.VIEW_JUMP_TILES;
    }

    isTargetGridReady() {
        for (const key of this.targetMapKeys) {
            if (!this.activeSquares.has(key)) return false;
        }
        return true;
    }

    requiresFullDetail(mapId) {
        return this.isMapWithin(mapId, MapManager.SCENE_READY_RANGE_TILES);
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

    installMap(key, source, playerChunkReady, border = false) {
        return this.loadMap(key, signal =>
            this.installSquare(key, source, () => !signal.aborted && !this.disposed, signal, playerChunkReady), border);
    }

    async buildWindow(incoming, current) {
        for (const [key, scene] of incoming) this.retainSquare(key, scene);
        this.squares = new Map([...this.activeSquares, ...incoming]);
        this.trimSquareCache(this.squares);
        const playerKey = this.windowKey;
        const playerChunkReady = Promise.withResolvers();
        if (!incoming.has(playerKey) || this.terrain.has(playerKey)) playerChunkReady.resolve(true);
        // A resident map is already drawable. A newly available neighbour
        // can improve its border without blocking publication of the grid.
        const required = [];
        const borders = [];
        for (const [key, source] of incoming) {
            const mesh = this.terrain.get(key);
            if (!mesh || !this.canReuseMap(key, source, mesh)) required.push([key, source]);
            else if (this.needsBorderUpdate(source, mesh, incoming)) borders.push(key);
        }
        const queue = required.values();
        const builds = Array.from({ length: Math.min(this.parallelism, required.length) }, async () => {
            while (current()) {
                const { value, done } = queue.next();
                if (done) return;
                const isPlayerSquare = value[0] === playerKey;
                try {
                    await this.installMap(...value,
                        isPlayerSquare ? true : playerChunkReady.promise);
                } finally {
                    if (isPlayerSquare) playerChunkReady.resolve(current() && this.terrain.has(playerKey));
                }
                if (current()) this.onDraw();
            }
        });
        const results = await Promise.allSettled(builds);
        const failed = results.find(result => result.status === "rejected");
        if (failed) throw failed.reason;
        if (!current()) return;
        for (const [key, source] of incoming) {
            if ((source.locRevision ?? 0) === this.getLocRevision(key)) continue;
            const refreshed = this.recentSquares.get(key);
            if (refreshed?.locRevision === this.getLocRevision(key)) incoming.set(key, refreshed);
        }
        this.gridTransitionPending = false;
        this.viewJumped = false;
        this.activeSquares = incoming;
        this.squares = incoming;
        this.trimSquareCache(incoming);
        this.onDraw();
        return borders;
    }

    async prepareWindows() {
        if (this.preparingWindow) return;
        this.preparingWindow = true;
        try {
            while (this.pendingWindow && !this.disposed && !this.signal.aborted) {
                const { mx, mz, key, request, foreground, background } = this.pendingWindow;
                this.pendingWindow = undefined;
                const current = () => !this.disposed && !this.signal.aborted && request === this.gridRevision;
                try {
                    const incoming = await this.download(foreground, true);
                    if (!current()) continue;
                    if (this.hasTerrain(mx, mz) && !incoming.has(key)) {
                        throw new Error(`The player's map square ${key} is unavailable.`);
                    }
                    this.targetMapKeys = new Set(incoming.keys());
                    const borders = await this.buildWindow(incoming, current);
                    if (!current()) continue;
                    this.initialWindow.resolve(this.isSceneReady());

                    for (const key of borders) {
                        if (!current()) break;
                        if (this.pendingLocReloads.has(key)) continue;
                        try {
                            await this.installMap(key, incoming.get(key), true, true);
                            if (current()) this.onDraw();
                        } catch (error) {
                            if (current()) console.warn("Map border refresh failed", error);
                        }
                    }

                    // TSPS starts offscreen work after publication and allows one
                    // background square at a time. The next near group takes over
                    // immediately when movement supersedes this window.
                    for (const square of background) {
                        if (!current()) break;
                        if (this.terrain.has(`${square.mx},${square.mz}`)) continue;
                        const neighbors = await this.download([square]);
                        if (!current()) break;
                        for (const [key, source] of neighbors) {
                            this.retainSquare(key, source);
                            await this.installMap(key, source, true);
                            if (!current()) break;
                            // Offscreen maps are resident but do not join the drawn grid.
                            this.trimSquareCache(this.activeSquares);
                            this.onDraw();
                        }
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
            this.preparingWindow = false;
        }
    }

    suspend() {
        for (const {controller} of this.pendingLocReloads.values()) controller.abort();
        this.pendingLocReloads.clear();
        this.gridRevision++;
        this.pendingWindow = undefined;
        this.gridMapIdSet.clear();
        this.windowKey = undefined;
        this.gridTransitionPending = false;
        this.viewJumped = false;
        this.cancelObsoleteSceneBuilds();
    }

    update(next, refresh = false) {
        const jumped = this.jumpedSinceUpdate(next.x, next.z);
        this.viewX = next.x;
        this.viewZ = next.z;
        const mx = getMapIndexFromTile(next.x), mz = getMapIndexFromTile(next.z);
        const key = `${mx},${mz}`;
        const candidates = windowSquares(next.x, next.z).filter(square => this.hasTerrain(square.mx, square.mz));
        const foreground = [];
        const background = [];
        for (const square of candidates) {
            const group = this.requiresFullDetail(square.mapId) ? foreground : background;
            group.push(square);
        }
        const foregroundKey = foreground.map(square => square.mapId).sort((a, b) => a - b).join(",");
        if (!refresh && key === this.windowKey && foregroundKey === this.foregroundKey) {
            if (jumped && this.gridTransitionPending) this.viewJumped = true;
            return;
        }
        this.viewJumped ||= jumped;
        this.gridTransitionPending = true;
        this.gridMapIdSet = new Set(candidates.map(({mx, mz}) => `${mx},${mz}`));
        this.foregroundKey = foregroundKey;
        this.windowKey = key;
        this.pendingWindow = { mx, mz, key, foreground, background, request: ++this.gridRevision };
        // Keep a preload that just came into view. The revision still guards
        // publication of the group, while each retained square can finish.
        const required = new Set(foreground.map(({mx, mz}) => `${mx},${mz}`));
        this.cancelObsoleteSceneBuilds(refresh ? undefined : required);
        void this.prepareWindows();
    }

    async reloadLocGeometry(key, request, getVersion, install, next) {
        const square = this.terrain.get(key);
        if (!square || !this.squares.has(key)) {
            // An in-flight initial build may already have captured older loc data.
            if (this.targetMapKeys.has(key) || this.windowKey === key) this.update(next, true);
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
    }

    addMeshBytes(key, mesh, bytes) {
        if (this.terrain.get(key) !== mesh) return;
        mesh.bytes += bytes;
        this.terrainBytes += bytes;
        this.trimSquareCache(this.squares);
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
