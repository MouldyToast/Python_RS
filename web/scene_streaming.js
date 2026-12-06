const MAX_RESIDENT_SQUARES = 16;
const MAX_TERRAIN_BYTES = 128 * 1024 * 1024;

// TSPS gates the initial scene on the near view, plus one 8-tile chunk of padding.
const INITIAL_VIEW_RANGE = 25 + 8;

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
    const mx = x >> 6, mz = z >> 6;
    const candidates = [];
    for (let dx = -1; dx <= 1; dx++) {
        for (let dz = -1; dz <= 1; dz++) {
            const sx = mx + dx, sz = mz + dz;
            const distance = Math.max(Math.abs(x - (sx * 64 + 32)) - 32,
                Math.abs(z - (sz * 64 + 32)) - 32, 0);
            candidates.push({ mx: sx, mz: sz, distance, offset: Math.hypot(dx, dz) });
        }
    }
    return candidates.sort((a, b) => a.distance - b.distance || a.offset - b.offset);
}

async function readWindow(candidates, readSquare, loaded, signal, foreground) {
    const squares = await Promise.all(candidates.map(({ mx, mz }) =>
        loaded.get(`${mx},${mz}`) ?? readSquare(mx, mz, false, signal).catch(error => {
            if (foreground || error.name === "AbortError") throw error;
            console.warn(`Map square ${mx},${mz} could not be loaded`, error);
            return undefined;
        })));
    return new Map(squares.filter(Boolean).map(square => [square.square.join(","), square]));
}

export function createSceneStreaming(center, { signal, parallelism, readSquare, installSquare, releaseMesh, onDraw }) {
    const centerKey = center.square.join(",");
    let squares = new Map([[centerKey, center]]);
    let activeSquares = squares;
    const recentSquares = new Map(squares);
    const terrain = new Map();
    let terrainBytes = 0;
    let windowKey;
    let initialForeground;
    let windowRequest = 0;
    let pendingWindow;
    let preparingWindow = false;
    let windowController;
    let disposed = false;
    const initialWindow = Promise.withResolvers();
    let initialReady = false;

    function retainSquare(key, square) {
        recentSquares.delete(key);
        recentSquares.set(key, square);
    }

    function trimSquareCache(active) {
        for (const key of recentSquares.keys()) {
            if (recentSquares.size <= MAX_RESIDENT_SQUARES && terrainBytes <= MAX_TERRAIN_BYTES) break;
            if (active.has(key)) continue;
            recentSquares.delete(key);
            const mesh = terrain.get(key);
            if (!mesh) continue;
            releaseMesh(mesh);
            terrainBytes -= mesh.bytes;
            terrain.delete(key);
        }
    }

    function download(candidates, foreground = false) {
        return readWindow(candidates, readSquare, recentSquares, AbortSignal.any([signal, windowController.signal]), foreground);
    }

    async function buildWindow(incoming, current) {
        for (const [key, scene] of incoming) retainSquare(key, scene);
        squares = new Map([...activeSquares, ...incoming]);
        trimSquareCache(squares);
        const windowSignal = AbortSignal.any([signal, windowController.signal]);
        const queue = incoming.entries();
        const builds = Array.from({ length: Math.min(parallelism, incoming.size) }, async () => {
            while (current()) {
                const { value, done } = queue.next();
                if (done) return;
                await installSquare(...value, current, windowSignal);
                if (current()) onDraw();
            }
        });
        const results = await Promise.allSettled(builds);
        const failed = results.find(result => result.status === "rejected");
        if (failed) throw failed.reason;
        if (!current()) return;
        activeSquares = incoming;
        squares = incoming;
        trimSquareCache(incoming);
        onDraw();
    }

    async function prepareWindows() {
        if (preparingWindow) return;
        preparingWindow = true;
        try {
            while (pendingWindow && !disposed && !signal.aborted) {
                const { x, z, key, request } = pendingWindow;
                pendingWindow = undefined;
                const current = () => !disposed && !signal.aborted && request === windowRequest;
                windowController = new AbortController();
                const candidates = windowSquares(x, z);
                try {
                    const foreground = initialReady ? candidates
                        : candidates.filter(square => square.distance <= INITIAL_VIEW_RANGE);
                    const incoming = await download(foreground, !initialReady);
                    if (!current()) continue;
                    if (!incoming.has(key)) {
                        throw new Error("The player's map square is unavailable.");
                    }
                    await buildWindow(incoming, current);
                    if (!current()) continue;
                    if (initialReady) continue;
                    initialReady = true;
                    initialWindow.resolve(true);

                    const background = candidates.filter(square => square.distance > INITIAL_VIEW_RANGE);
                    if (!background.length) continue;
                    const neighbors = await download(background);
                    if (!current() || !neighbors.size) continue;
                    // Revisit near meshes so their borders can use the newly loaded height samples.
                    await buildWindow(new Map([...incoming, ...neighbors]), current);
                } catch (error) {
                    if (current()) {
                        trimSquareCache(squares);
                        windowKey = undefined;
                        initialWindow.resolve(false);
                        console.warn("Could not load neighboring map squares", error);
                    }
                }
            }
        } finally {
            preparingWindow = false;
        }
    }

    function streamWindow(next, refresh = false) {
        const mx = next.x >> 6, mz = next.z >> 6;
        const key = `${mx},${mz}`;
        const foreground = !initialReady && windowSquares(next.x, next.z)
            .filter(square => square.distance <= INITIAL_VIEW_RANGE)
            .map(({ mx, mz }) => `${mx},${mz}`).sort().join("|");
        if (!refresh && key === windowKey && (initialReady || foreground === initialForeground)) return;
        initialForeground = foreground;
        windowKey = key;
        pendingWindow = { x: next.x, z: next.z, key, request: ++windowRequest };
        windowController?.abort();
        void prepareWindows();
    }

    return {
        get squares() { return squares; },
        initialWindowReady: initialWindow.promise,
        recentSquares,
        terrain,
        streamWindow,
        setMesh(key, mesh) {
            const existing = terrain.get(key);
            if (existing) releaseMesh(existing, mesh);
            terrainBytes += mesh.bytes - (existing?.bytes ?? 0);
            terrain.set(key, mesh);
        },
        addMeshBytes(key, mesh, bytes) {
            if (terrain.get(key) !== mesh) return;
            mesh.bytes += bytes;
            terrainBytes += bytes;
            trimSquareCache(squares);
        },
        dispose() {
            disposed = true;
            initialWindow.resolve(false);
            windowController?.abort();
            pendingWindow = undefined;
            for (const mesh of terrain.values()) releaseMesh(mesh);
            terrain.clear();
            recentSquares.clear();
            squares.clear();
            activeSquares.clear();
        },
    };
}
