"""Optional B2 response markers and out-of-window clock exchanges. No production hooks."""

from time import get_clock_info, monotonic_ns


def replace_once(body, marker, replacement):
    if body.count(marker) != 1:
        raise ValueError(f"Stale B2 marker: {marker}")
    return body.replace(marker, replacement)


# Use a private port, outside normal worker message IDs and request accounting.
WORKER = """
addEventListener("message", e => {
    if (e.data?.b2 !== true) return;
    e.stopImmediatePropagation();
    e.ports[0].postMessage([performance.now(), performance.timeOrigin, !!globalThis.sceneProbe]);
}, true);
"""
PAGE = """
window.b2 = {
    rows: [], started: 0, finished: 0, decodes: [], workers: [], changes: [],
    end(time, state) {
        const end = performance.now();
        if (++this.finished > 120000) return;
        this.rows.push([this.started, time, this.start, end, state, this.serial, this.sceneFrame]);
    },
    async clocks() {
        return Promise.all(this.workers.map(async worker => {
            const samples = [];
            for (let i = 0; i < 5; i++) {
                const {port1,port2} = new MessageChannel();
                const reply = new Promise(resolve => port1.onmessage = e => resolve(e.data));
                const start = performance.now();
                worker.postMessage({b2:true}, [port2]);
                const [stamp, origin, detail] = await reply;
                samples.push([start,stamp,performance.now(),origin,detail]);
                port1.close();
            }
            return samples;
        }));
    }
};
"""


def instrument(path, body):
    if path == "/game/worker/RenderDataWorker.js":
        return WORKER + body
    if path == "/game/worker/RenderDataWorkerPool.js":
        marker = "const pending = new Map();"
        return PAGE + replace_once(body, marker, marker + " b2.workers.push(worker);")
    if path == "/network/packet/ServerBinaryDecoder.js":
        marker = 'return {type: "loc_add_change", payload: {...payload, locId, opFlags, ops}};'
        return replace_once(body, marker, """
        const packet = {type: "loc_add_change", payload: {...payload, locId, opFlags, ops}};
        if (payload.tile.x === 3222 && payload.tile.y === 3218)
            b2.decodes.push([performance.now(),locId,payload.level,payload.shape,payload.rotation,opFlags]);
        return packet;""")
    if path == "/game/render/Renderer.js":
        marker = "const sample = globalThis.sceneProbe?.callback(this, time, limit);"
        body = replace_once(body, marker, """
            b2.started++;
            b2.start = performance.now();
            b2.serial = b2.sceneFrame = undefined;
            b2.state = "other";
        """ + marker)
        marker = "globalThis.sceneProbe?.frame(sample, time);"
        body = replace_once(body, marker, 'b2.end(time, "paced");' + marker)
        return replace_once(body, "render(time);", "render(time); b2.end(time, b2.state);")
    if path == "/scene.js":
        marker = "globalThis.sceneProbe?.draw(mapManager, squareReady, true);"
        body = replace_once(body, marker, 'b2.state = "held";' + marker)
        # render() applies uploads AFTER draw(). Snapshot the drawn serial here.
        marker = "const q0=terrain.get(key0);"
        return replace_once(body, marker, marker + """
            b2.state = renderer.worldImageMasked ? "masked" : "draw";
            b2.sceneFrame = frameNumber;
            if (squareReady && !renderer.worldImageMasked && q0 && mapManager.visibleMaps.includes(q0))
                b2.serial = q0.auditSerial;
            if (b2.grid !== mapManager.viewRangeTiles || b2.distance !== renderDistance ||
                b2.lod !== lodDistance || b2.level !== level) {
                b2.grid = mapManager.viewRangeTiles;
                b2.distance = renderDistance;
                b2.lod = lodDistance;
                b2.level = level;
                b2.changes.push([frameNumber,b2.grid,b2.distance,b2.lod,b2.level]);
            }
        """)
    return body


def collector(script):
    # A per-event number detects gaps even if the WebSocket batch IDs look complete.
    marker = "const probe = new PageProbe(event => {"
    script = replace_once(script, marker, "let emitted = 0; " + marker + " event.sequence = ++emitted;")
    marker = "if (batch.length || end) send(end);"
    return replace_once(script, marker, marker + """
        if (end) window.b2.final = {seq, emitted, dropped, queued:queue.length, frames:b2.finished};
    """)


async def metrics(page):
    result = await page.call("Performance.getMetrics")
    return {m["name"]: m["value"] for m in result["metrics"]
            if m["name"] in ("Timestamp", "TaskDuration", "JSHeapUsedSize")}


async def exchange(page):
    # Bracket each remote read with local monotonic timestamps, never with wall time.
    samples = {"page": [], "cdp": []}
    for _ in range(5):
        start = monotonic_ns()
        stamp = await page.evaluate("performance.now()")
        samples["page"].append([start / 1e6, stamp, monotonic_ns() / 1e6])
        start = monotonic_ns()
        stamp = (await metrics(page))["Timestamp"] * 1000
        samples["cdp"].append([start / 1e6, stamp, monotonic_ns() / 1e6])
    if page.record["observer"] != "external":
        samples["workers"] = await page.evaluate("b2.clocks()")
    return samples


async def begin(page):
    await page.call("Performance.enable")
    record = page.record
    record["clockResolutionMs"] = get_clock_info("monotonic").resolution * 1000
    record["before"] = await exchange(page)
    # Independent callback stream shared by all arms. It is not a display timestamp.
    record["display"] = await page.evaluate("""(async () => {
        let t = performance.now(), step = Infinity;
        for (let i=0; i<10000; i++) {
            const n = performance.now();
            if (n>t) step = Math.min(step,n-t);
            t = n;
        }
        const {yaw,pitch} = testCurrentScene().getCameraAngles() ?? {};
        return {step,origin:location.origin,isolated:crossOriginIsolated,
            viewport:[innerWidth,innerHeight],distance:R.osrsClient.renderDistance,
            grid:M.viewRangeTiles,keys:[...M.targetMapKeys],yaw,pitch,
            power:(await navigator.getBattery?.())?.charging ?? null,
            scale:R.osrsClient.mobileEffectiveResolutionScale ?? 1,cap:R.getEffectiveFpsLimit(),
            preset:localStorage.getItem('rl.config.performance.mode')};
    })()""")


async def finish(page):
    record = page.record
    record["after"] = await exchange(page)
    if record["observer"] != "external":
        record["timing"] = await page.evaluate("""(() => {
            const {rows,started,finished,decodes,changes,final} = b2;
            return {rows,started,finished,decodes,changes,final,endMs:performance.now()};
        })()""")
