// Imported only by browser_probe.py. Never retain scene objects, buffer contents or game messages.
const now = () => performance.now();
const epoch = () => performance.timeOrigin + now();

// Walk known binary fields only. In particular, don't enumerate tiles, vertices or model objects.
export function buffers(data, transfer = []) {
    const seen = new Set(transfer);
    let moved = 0, shared = 0, cloned = 0;
    for (const buffer of seen) moved += buffer.byteLength;
    function add(view) {
        const buffer = ArrayBuffer.isView(view) ? view.buffer : view;
        if (!buffer || seen.has(buffer)) return;
        if (buffer instanceof ArrayBuffer) cloned += buffer.byteLength;
        else if (typeof SharedArrayBuffer !== "undefined" && buffer instanceof SharedArrayBuffer)
            shared += buffer.byteLength;
        else return;
        seen.add(buffer);
    }
    for (const obj of [data, data?.scene, data?.resident, data?.nativeScenery, data?.doors?.nativeScenery]) {
        if (!obj || Array.isArray(obj) || typeof obj !== "object" || ArrayBuffer.isView(obj)) continue;
        for (const field of Object.values(obj)) add(field);
        for (const map of obj.collisionDatas ?? []) add(map.flags);
        for (const name of ["tilePresenceByLevel", "tileLocOffsetsByLevel", "tileLocIdsByLevel", "tileLocTypeRotByLevel"])
            for (const view of obj[name] ?? []) add(view);
    }
    return {moved, cloned, shared, transferCount: transfer.length};
}

class Metrics {
    counts = {};
    times = {};
    count(name, n = 1) { this.counts[name] = (this.counts[name] ?? 0) + n; }
    span(name) {
        const start = now();
        return () => {
            this.times[name] = (this.times[name] ?? 0) + now() - start;
            this.count(name + ".completed");
        };
    }
    range(batch, start, bytes, client) {
        this.count(bytes ? "range.ok" : "range.failed");
        this.count("range.bytes", bytes);
        this.count("range.groups", batch.groups.length);
        this.times.range = (this.times.range ?? 0) + now() - start;
        this.peak("range.pending", client.pending.size);
        this.peak("range.active", client.activeFetches);
    }
    peak(name, n) { this.counts[name] = Math.max(n, this.counts[name] ?? 0); }
    group(cache, id) {
        if (cache.probeLayer) this.count(cache.probeLayer +
            ((cache.modelDataCache ?? cache.entries).has(id) ? ".hit" : cache.pending?.has(id) ? ".pending" : ".miss"));
    }
}

// The pool serialises load jobs. Other operations can overlap them. Mark contested
// intervals explicitly instead of silently assigning shared cache work to a job.
export class WorkerProbe {
    jobs = new Map();
    idle = new Metrics();
    get active() { return this.load ?? this.idle; }
    count(...args) { this.active.count(...args); }
    peak(...args) { this.active.peak(...args); }
    span(name) {
        if (name === "geometry") this.count("geometry.started");
        return this.active.span(name);
    }
    range(...args) { this.active.range(...args); }
    group(cache, id) {
        this.active.group(cache, id);
        if (cache.probeLayer !== "model" || !this.load) return;
        // Border preparation can hit meshes loaded earlier in this same job.
        // Count first accesses separately, retaining only bounded numeric IDs.
        const seen = this.load.models ??= new Set();
        if (seen.has(id)) return;
        if (seen.size >= 4096) return this.peak("model.truncated", 1);
        seen.add(id);
        this.count((cache.modelDataCache ?? cache.entries).has(id) ? "model.firstHit" :
            cache.pending?.has(id) ? "model.firstPending" : "model.firstMiss");
    }

    modelReuse(loader, id) {
        this.peak("model.retained", loader.modelDataCache.size);
        if (!this.load?.models?.has(id)) this.group(loader, id);
    }

    receive(id, operation) {
        const job = new Metrics();
        job.received = epoch();
        job.load = operation === "load";
        if (this.jobs.size) {
            job.overlap = true;
            for (const other of this.jobs.values()) other.overlap = true;
        }
        if (job.load) this.load = job;
        this.jobs.set(id, job);
    }
    reply(id, reply, failed = false) {
        const job = this.jobs.get(id);
        if (!job) return;
        this.jobs.delete(id);
        if (this.load === job) this.load = undefined;
        const outside = this.idle;
        this.idle = new Metrics();
        return {received: job.received, counts: job.counts, times: job.times,
            overlap: job.overlap, outside, failed, bytes: buffers(reply?.result, reply?.transfer), sent: epoch()};
    }
}

export class PageProbe extends Metrics {
    seq = 0;
    workers = new WeakMap();
    requests = new WeakMap();
    queued = new WeakMap();
    snapshots = new WeakMap();
    results = new WeakMap();
    grids = new WeakMap();
    scheduling = new WeakMap();
    gates = new WeakMap();
    preloaded = new WeakSet();
    targets = new WeakMap();
    detailTarget(mesh, far) {
        if (this.targets.has(mesh) && this.targets.get(mesh) !== far) this.count("detail.thresholdCrossing");
        this.targets.set(mesh, far);
    }
    removed(mesh) {
        if (this.preloaded.delete(mesh)) this.count("preload.discardedUnused");
    }
    owners = new WeakMap();
    frames = new WeakMap();
    nextWorker = 0;
    instances = new WeakMap();
    view(signal, mode, revision, regionX, regionY) {
        const id = ++this.seq;
        this.requests.set(signal, {id, attempts: {}});
        this.event("view", {id, mode, revision, regionX, regionY});
        return id;
    }
    publishInstance(instance, build, id) {
        this.instances.set(instance, {build, id});
        this.event("instancePublished", {id});
    }
    constructor(emit) {
        super();
        this.event = (type, fields) => emit({type, t: now(), ...fields});
    }
    grid(m, refresh) {
        const required = [...m.targetMapKeys];
        const head = m.foreground?.[0]?.key;
        const signature = [m.gridRevision, m.windowKey, head, ...required].join("/");
        for (const key of m.visibleKeys ?? []) {
            if (this.preloaded.delete(m.terrain.get(key))) this.count("preload.reuse");
        }
        const old = this.grids.get(m);
        if (!refresh && old?.signature === signature) return;
        this.close(m, "superseded");
        const id = ++this.seq;
        this.grids.set(m, {id, signature, required});
        this.event("grid", {id, head, waitForVisible: !!m.streamingPolicy?.waitForVisible, grid: m.gridRevision, key: m.windowKey, required, refresh,
            tile: [m.viewX, m.viewZ], jumped: m.viewJumped, distance: m.viewRangeTiles,
            plane: m.client.worldRenderer?.getPlayerRawPlane?.(),
            resident: required.filter(k => !m.invalidMapIds.has(k) && m.isTargetMapReady(k)),
            carried: required.map(k => this.owners.get(m.loadingMapIds.get(k))).filter(Boolean)});
    }
    close(m, reason) {
        const grid = this.grids.get(m);
        if (grid && !grid.done) this.event("unfinished", {id: grid.id, reason});
        this.grids.delete(m);
    }
    publish(m) {
        const grid = this.grids.get(m);
        if (grid) this.event("publish", {id: grid.id, retained: m.retainedScenery.size,
            retainedBytes: [...m.retainedScenery].reduce((sum, key) => sum + (m.terrain.get(key)?.bytes ?? 0), 0),
            missing: grid.required.filter(k => m.invalidMapIds.has(k))});
    }
    draw(m, ready, held, masked, instance, plane, controls, position, zoom) {
        this.frameState = held ? "held" : masked ? "masked" : "draw";
        if (held || masked || !ready || document.hidden) return;
        if (instance) {
            const published = this.instances.get(instance);
            if (published && published.build === instance.applied) {
                this.event("instanceDraw", {id: published.id, plane});
                this.instances.delete(instance);
            }
            return;
        }
        const grid = this.grids.get(m);
        if (!grid || grid.done) return;
        const key = m.windowKey;
        const present = k => m.activeSquares.has(k) && m.terrain.has(k) &&
            !m.invalidMapIds.has(k) && !m.client.worldRenderer?.activeLocReloads?.has(k) && m.isTargetMapReady(k);
        if (!present(key) || [(position.x + .5) >> 6, (position.z + .5) >> 6].join(",") !== key) return;
        if (!grid.player) {
            grid.player = true;
            this.event("playerDraw", {id: grid.id, plane});
        }
        if (m.gridTransitionPending || !grid.required.every(present)) return;
        grid.done = true;
        this.event("viewDraw", {id: grid.id, plane, ...controls.getCameraAngles(), zoom,
            resolutionScale: m.client.mobileEffectiveResolutionScale,
            residentBytes: m.terrainBytes, meshes: m.terrain.size, sources: m.recentSquares.size});
    }
    request(m, key, signal, job, mode) {
        const id = ++this.seq;
        const request = {id, attempts: {}, manager: new WeakRef(m), key};
        this.requests.set(signal, request);
        this.owners.set(job, id);
        this.event("request", {id, transition: this.grids.get(m)?.id, grid: m.gridRevision, key,
            revision: m.getLocRevision(key), reload: m.client.worldRenderer?.locReloadVersions?.get(key),
            effective: m.streamPriority(key), far: !!job.farOnly, detail: job.detail,
            sameDetail: mode === "stream" && m.terrain.has(key) && !!m.terrain.get(key).farOnly === !!job.farOnly,
            mode, priority: key === m.windowKey ? "player" : m.targetMapKeys.has(key) ? "required" :
                m.activeViewKeys.has(key) ? "visible" : "background", prior: this.owners.get(m.terrain.get(key))});
    }
    mark(signal, type, fields) {
        const request = this.requests.get(signal);
        if (request) this.event(type, {id: request.id, ...fields});
    }
    mapSnapshot(input, manager, key) {
        // loadMap retries the same frozen input after the live timer may have fired.
        if (this.snapshots.has(input)) return this.snapshots.get(input);
        const renderer = manager?.client.worldRenderer;
        const queued = renderer?.pendingLocReloadMaps?.get(key);
        const active = renderer?.activeLocReloads?.get(key);
        const group = request => request?.groups === 3 ? "mixed" : request?.group ?? "none";
        const edits = changes => changes && [changes.extraLocs?.length, changes.locOverrides?.length,
            changes.locAnimationOverrides?.length];
        const snapshot = {
            pending: input.pendingChange, timer: renderer ? group(queued) : undefined,
            active: manager ? group(active) : undefined, timerRevision: queued?.revision,
            resident: manager?.terrain.has(key), local: edits(input.locUpdates), padded: edits(input.sceneLocUpdates),
        };
        this.snapshots.set(input, snapshot);
        return snapshot;
    }
    queue(job, depth) {
        const {input, loader: op} = job;
        const key = (input?.square ?? input?.scene?.square)?.join?.(",");
        const owner = this.requests.get(job.signal);
        const parent = owner?.id ?? (op === "minimap" ? this.owners.get(this.owners.get(input?.scene)) : undefined);
        const attemptKey = op + "/" + key;
        const attempt = owner ? (owner.attempts[attemptKey] ?? 0) + 1 : 1;
        if (owner) owner.attempts[attemptKey] = attempt;
        const record = {id: ++this.seq, parent, op, key, attempt, depth, pinned: !!job.worker,
            effective: owner?.manager?.deref()?.streamPriority(key),
            plane: input?.level, allPlanes: input?.allPlanes, partial: input?.doorOnly ? "door" : input?.locOnly ? "loc" :
                input?.doorOnly === false && input?.locOnly === false ? "full" : input?.locUpdate,
            view: input?.worldEntity ? "entity" : input?.instance ? "instance" : "root"};
        if (op === "map") record.snapshot = this.mapSnapshot(input, owner?.manager?.deref(), key);
        this.queued.set(job, record);
        this.event("queue", record);
    }
    cancel(job, reason) {
        const record = this.queued.get(job);
        this.event("queueEnd", {id: record?.id, parent: record?.parent, op: record?.op, reason});
    }
    endUnsent() {
        if (!this.next) return;
        const {id, parent, op} = this.next;
        this.next = this.dispatchOwner = undefined;
        this.event("queueEnd", {id, parent, op, reason: "dispatch without send"});
    }
    dispatch(job) {
        // The pool calls send synchronously unless the worker rejects before posting.
        // A later dispatch or a direct request must never inherit that job.
        this.endUnsent();
        this.next = this.queued.get(job);
        this.dispatchOwner = this.requests.get(job.signal);
        const record = this.next;
        queueMicrotask(() => {
            if (this.next === record) this.endUnsent();
        });
    }
    send(worker, message, operation, payload) {
        if (operation !== "load") this.endUnsent();
        let state = this.workers.get(worker);
        if (!state) {
            state = {worker: this.nextWorker++, jobs: new Map()};
            this.workers.set(worker, state);
        }
        const {id, parent, op} = this.next ?? {id: ++this.seq, op: operation};
        this.next = undefined;
        const bytes = buffers(operation === "load" ? payload.input : payload);
        const job = {id, parent, op, worker: state.worker, message};
        state.jobs.set(message, job);
        const owner = this.dispatchOwner;
        this.dispatchOwner = undefined;
        if (owner?.manager) this.scheduling.set(job, owner);
        const m = owner?.manager?.deref();
        this.event("send", {...job, bytes, epoch: epoch(), effective: m?.streamPriority(owner.key), grid: m?.gridRevision});
    }
    reply(worker, message, result, stats, late) {
        const state = this.workers.get(worker);
        const job = state?.jobs.get(message);
        if (!job) return;
        state.jobs.delete(message);
        const received = epoch();
        if (result && typeof result === "object") {
            this.results.set(result, job);
            if (job.op === "instance-terrain" && result.mapData instanceof Map) {
                for (const data of result.mapData.values()) this.results.set(data, job);
            }
        }
        this.event("reply", {...job, ...stats, late, epoch: received});
    }
    stop(worker, reason) {
        for (const job of this.workers.get(worker)?.jobs.values() ?? []) this.event("workerEnd", {...job, reason});
    }
    blocked(m, pending, head, front) {
        const gate = front?.mapId ?? head;
        const key = `${gate >> 8},${gate & 255}`;
        for (const entry of pending) {
            if (entry === front) continue;
            const job = this.results.get(entry.data);
            if (!job || this.gates.has(entry)) continue;
            this.gates.set(entry, true);
            this.event("uploadBlocked", {parent: job.parent, grid: m.gridRevision, key,
                blocker: this.owners.get(m.loadingMapIds.get(key)), player: key === m.windowKey,
                gate: !front ? "awaitHead" : gate === head ? "prepareHead" : "ordered"});
        }
    }
    upload(data, type, fields) {
        const job = this.results.get(data);
        if (type === "install" || type === "prepare" || type === "uploadQueue") {
            const owner = this.scheduling.get(job);
            const m = owner?.manager?.deref();
            if (m) fields = {...fields, effective: m.streamPriority(owner.key), grid: m.gridRevision};
        }
        this.event(type, {id: job?.id, parent: job?.parent, ...fields});
    }
    install(data, square, signal, key) {
        const parent = this.requests.get(signal)?.id ?? this.results.get(data)?.id;
        if (parent) this.owners.set(square, parent);
        const m = this.requests.get(signal)?.manager?.deref();
        if (m?.streamPriority(key) === "offscreen") this.preloaded.add(square);
        this.upload(data, "install", {key, parent, bytes: square.bytes, worldView: square.worldViewId,
            icons: !!data.minimapIcons, floors: data.minimapTerrain?.map(Boolean), tracks: data.sceneryTracks?.length});
    }
    callback(renderer, time, limit) {
        let frame = this.frames.get(renderer);
        if (!frame) this.frames.set(renderer, frame = {});
        const active = !document.hidden && document.hasFocus();
        frame.gap = active && frame.active ? time - frame.last : undefined;
        if (!active) frame.previous = undefined;
        frame.active = active;
        frame.last = time;
        frame.limit = limit;
        return frame;
    }
    frame(frame, time, start, fps) {
        const state = start === undefined ? "paced" : this.frameState ?? "other";
        this.frameState = undefined;
        const rendered = frame.active && state === "draw";
        const spacing = rendered && frame.previous !== undefined ? time - frame.previous : undefined;
        if (rendered) frame.previous = time;
        this.event("frame", {state, gap: frame.gap, active: frame.active, spacing, limit: frame.limit,
            cpu: start === undefined ? undefined : now() - start, fps});
    }
    settings(renderer, gl, backend, textureSize, smoothTerrain) {
        const ext = gl.getExtension("WEBGL_debug_renderer_info");
        this.event("settings", {renderer: renderer.constructor.name, gpu: gl.getParameter(ext?.UNMASKED_RENDERER_WEBGL ?? gl.RENDERER),
            multiDraw: backend.supportsMultiDraw, textureSize, smoothTerrain, roof: renderer.roofCutawayGeometry,
            brightness: renderer.osrsClient.brightness, fpsLimit: renderer.getEffectiveFpsLimit(),
            distance: renderer.osrsClient.renderDistance, width: gl.canvas.width, height: gl.canvas.height,
            scale: renderer.osrsClient.mobileEffectiveResolutionScale, dpr: devicePixelRatio, viewport: [innerWidth, innerHeight]});
    }
    sample() {
        this.event("sample", {counts: this.counts, times: this.times, heap: performance.memory?.usedJSHeapSize,
            hidden: document.hidden, focus: document.hasFocus(), viewport: [innerWidth, innerHeight], dpr: devicePixelRatio});
        this.counts = {};
        this.times = {};
    }
}

function connect(path) {
    const socket = new WebSocket("ws://" + location.host + path);
    let seq = 0, dropped = 0, queue = [];
    const probe = new PageProbe(event => {
        if (queue.length < 2048) queue.push(event);
        else dropped++;
    });
    const flush = (end = false) => {
        if (socket.readyState !== WebSocket.OPEN) return;
        const start = now();
        const events = queue;
        queue = [];
        // Keep each UTF-8 message below the game server's existing 4096 byte limit.
        let batch = [], size = 0;
        const send = final => {
            if (socket.bufferedAmount > 262144) dropped += batch.length;
            else socket.send(JSON.stringify({seq: ++seq, dropped, final, batch}));
            batch = [];
            size = 0;
        };
        for (const event of events) {
            const encoded = JSON.stringify(event);
            const bytes = /^[\x00-\x7F]*$/.test(encoded) ? encoded.length : new TextEncoder().encode(encoded).length;
            if (bytes > 3800) { dropped++; continue; }
            if (size + bytes + 1 > 3800) send(false);
            batch.push(event);
            size += bytes + 1;
        }
        if (batch.length || end) send(end);
        // Report on the next flush so this measurement never recursively sends itself.
        probe.times.flush = now() - start;
    };
    const longTasks = globalThis.PerformanceObserver?.supportedEntryTypes?.includes("longtask") ?? false;
    probe.event("browser", {ua: navigator.userAgent, cores: navigator.hardwareConcurrency, origin: location.origin,
        longTasks, timeOrigin: performance.timeOrigin, isolated: crossOriginIsolated});
    if (longTasks) new PerformanceObserver(list => {
        for (const {startTime, duration} of list.getEntries()) probe.event("longTask", {startTime, duration});
    }).observe({type: "longtask", buffered: true});
    navigator.storage?.estimate?.().then(({usage, quota}) => probe.event("storage", {usage, quota})).catch(() => {});
    let leaving = false;
    const timer = setInterval(() => { probe.sample(); flush(); }, 500);
    socket.onopen = () => flush();
    socket.onmessage = () => { clearInterval(timer); probe.sample(); flush(true); };
    socket.onclose = () => clearInterval(timer);
    const resetFrames = () => {
        probe.frames = new WeakMap();
        if (!leaving) { probe.sample(); flush(); }
    };
    document.addEventListener("visibilitychange", resetFrames);
    addEventListener("focus", resetFrames);
    addEventListener("blur", resetFrames);
    addEventListener("pagehide", () => { leaving = true; probe.sample(); flush(true); });
    addEventListener("pageshow", () => { leaving = false; });
    return probe;
}

const path = new URL(import.meta.url).pathname;
if (path.startsWith("/browser-probe/")) {
    globalThis.sceneProbe = typeof document === "undefined" ? new WorkerProbe() : connect(path.slice(0, -10));
}
