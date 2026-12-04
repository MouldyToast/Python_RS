const MAX_RESIDENT_SQUARES = 16;
const MAX_TERRAIN_BYTES = 128 * 1024 * 1024;

async function readWindow(x, z, readSquare, loaded, signal) {
    const candidates = [];
    for (let dx = -1; dx <= 1; dx++) {
        for (let dz = -1; dz <= 1; dz++) {
            const mx = x + dx, mz = z + dz;
            candidates.push(loaded.get(`${mx},${mz}`) ?? readSquare(mx, mz, false, signal).catch(error => {
                if (error.name === "AbortError") throw error;
                console.warn(`Map square ${mx},${mz} could not be loaded`, error);
                return undefined;
            }));
        }
    }
    return new Map((await Promise.all(candidates)).filter(Boolean)
        .map(square => [square.square.join(","), square]));
}

export function createSceneStreaming(center, { signal, parallelism, readSquare, installSquare, releaseMesh, onDraw }) {
    const centerKey = center.square.join(",");
    let squares = new Map([[centerKey, center]]);
    let activeSquares = squares;
    const recentSquares = new Map(squares);
    const terrain = new Map();
    let terrainBytes = 0;
    let windowKey;
    let windowRequest = 0;
    let pendingWindow;
    let preparingWindow = false;
    let windowFetch;
    let disposed = false;
    const initialWindow = Promise.withResolvers();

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

    async function prepareWindows() {
        if (preparingWindow) return;
        preparingWindow = true;
        try {
            while (pendingWindow && !disposed && !signal.aborted) {
                const { mx, mz, request } = pendingWindow;
                pendingWindow = undefined;
                const current = () => !disposed && !signal.aborted && request === windowRequest;
                try {
                    windowFetch = new AbortController();
                    let incoming;
                    try {
                        incoming = await readWindow(mx, mz, readSquare, recentSquares, windowFetch.signal);
                    } finally {
                        windowFetch = undefined;
                    }
                    if (!current()) continue;
                    if (!incoming.has(`${mx},${mz}`)) {
                        windowKey = undefined;
                        initialWindow.resolve();
                        continue;
                    }
                    for (const [key, scene] of incoming) retainSquare(key, scene);
                    squares = new Map([...activeSquares, ...incoming]);
                    trimSquareCache(squares);
                    const ordered = [...incoming].sort(([, a], [, b]) =>
                        Math.hypot(a.square[0] - mx, a.square[1] - mz) -
                        Math.hypot(b.square[0] - mx, b.square[1] - mz));
                    let nextSquare = 0;
                    const builds = Array.from({ length: Math.min(parallelism, ordered.length) }, async () => {
                        while (current() && nextSquare < ordered.length) {
                            const [key, scene] = ordered[nextSquare++];
                            await installSquare(key, scene, current);
                            if (current()) onDraw();
                        }
                    });
                    const results = await Promise.allSettled(builds);
                    const failed = results.find(result => result.status === "rejected");
                    if (failed) throw failed.reason;
                    if (!current()) continue;
                    activeSquares = incoming;
                    squares = incoming;
                    trimSquareCache(incoming);
                    initialWindow.resolve();
                    onDraw();
                } catch (error) {
                    if (current()) {
                        trimSquareCache(squares);
                        windowKey = undefined;
                        initialWindow.resolve();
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
        if (!refresh && key === windowKey) return;
        windowKey = key;
        pendingWindow = { mx, mz, request: ++windowRequest };
        windowFetch?.abort();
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
            if (existing) releaseMesh(existing);
            terrainBytes += mesh.bytes - (existing?.bytes ?? 0);
            terrain.set(key, mesh);
        },
        dispose() {
            disposed = true;
            initialWindow.resolve();
            windowFetch?.abort();
            pendingWindow = undefined;
            for (const mesh of terrain.values()) releaseMesh(mesh);
            terrain.clear();
            recentSquares.clear();
            squares.clear();
            activeSquares.clear();
        },
    };
}
