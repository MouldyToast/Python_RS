"""Verify cache-2796 square and instance tile draws through the production renderer."""
import argparse
from config import CURRENT_REVISION
from web.cache_transport import CACHE_ID
import asyncio
import base64
from concurrent.futures import Future
from contextlib import contextmanager
import json
from hashlib import sha256
from pathlib import Path
import re
import sys
from threading import Thread
from types import SimpleNamespace
from unittest.mock import patch

from playwright.sync_api import sync_playwright

from net import interface_codecs, interface_output
from net.browser_server import CacheScenes, serve_browser
from net.rebuild import rebuild_normal, rebuild_region


@contextmanager
def cache_server(cache, requests=None):
    requests = [] if requests is None else requests
    respond = CacheScenes.respond
    async def audit(server, connection, request):
        requests.append(request.path)
        return await respond(server, connection, request)
    ready = Future()
    async def run():
        try:
            from api.cache.cache_store import CacheStore
            from engine.game.npc_type_decoder import decode_all_npcs
            store = CacheStore(cache)
            try:
                npc_types = {2790: decode_all_npcs(store)[2790]}
            finally:
                store.close()
            game = SimpleNamespace(npc_world=SimpleNamespace(npc_types=npc_types))
            with (
                patch.object(CacheScenes, "respond", audit),
                patch.dict(sys.modules, {"web.export_scene": None}),
            ):
                async with serve_browser(0, 0, 1, cache_dir=cache, game=game) as server:
                    stopped = asyncio.Event()
                    ready.set_result((server.sockets[0].getsockname()[1], asyncio.get_running_loop(), stopped))
                    await stopped.wait()
        except Exception as exc:
            if not ready.done():
                ready.set_exception(exc)
            else:
                raise
    thread = Thread(target=lambda: asyncio.run(run()))
    thread.start()
    port, loop, stopped = ready.result()
    try:
        yield port
    finally:
        loop.call_soon_threadsafe(stopped.set)
        thread.join()


def hold_client_config(page, resume_name):
    def hold(route):
        response = route.fetch()
        source = response.text()
        marker = "async prepareCache(manifest, showPhase = () => {}) {"
        assert source.count(marker) == 1
        source = source.replace(marker, marker + f"""
            await new Promise(resolve => {{ window.{resume_name} = resolve; }});
        """)
        route.fulfill(response=response, body=source)

    page.route("**/game/OsrsClient.js", hold)


def renderer_probe(route):
    response = route.fetch()
    source = response.text()
    marker = "for (const square of [...mapManager.visibleMaps, ...deckSquares]) {"
    assert source.count(marker) == 1
    source = source.replace(marker, marker + '\n            const key = `${square.x >> 6},${square.z >> 6}`;')
    marker = "if (square.indexCount) drawTerrain(gl,"
    assert source.count(marker) == 1
    source = source.replace(marker, """
        const omit = window.omit;
        const terrainGL = omit && !omit.loc && key === omit.key ? {
            TRIANGLES: gl.TRIANGLES, UNSIGNED_INT: gl.UNSIGNED_INT,
            drawElements(mode, count, type, offset) {
                const start = offset / 4, end = start + count;
                const before = Math.min(end, omit.first);
                const after = Math.max(start, omit.first + omit.count);
                if (start <= omit.first && end >= omit.first + omit.count) omit.suppressed = true;
                if (before > start) gl.drawElements(mode, before - start, type, offset);
                if (after < end) gl.drawElements(mode, end - after, type, after * 4);
            }
        } : gl;
        if (square.indexCount) drawTerrain(terrainGL,""")
    marker = "gl.bindVertexArray(layouts.get(square.terrainBuffer));"
    assert source.count(marker) == 1
    source = source.replace(marker, marker + """
            if (window.traceKey === key) {
                const p = gl.getParameter(gl.CURRENT_PROGRAM);
                if (p !== program || gl.getParameter(gl.ELEMENT_ARRAY_BUFFER_BINDING) !== square.indexBuffer)
                    throw Error("Unexpected terrain draw bindings");
                window.terrainDrawState = [packedAttribute].map((location) => {
                    if (gl.getVertexAttrib(location,gl.VERTEX_ATTRIB_ARRAY_BUFFER_BINDING) !== square.terrainBuffer)
                        throw Error("Unexpected terrain attribute buffer");
                    if (!gl.getVertexAttrib(location,gl.VERTEX_ATTRIB_ARRAY_INTEGER) ||
                        gl.getVertexAttrib(location,gl.VERTEX_ATTRIB_ARRAY_TYPE) !== gl.UNSIGNED_INT ||
                        gl.getVertexAttrib(location,gl.VERTEX_ATTRIB_ARRAY_SIZE) !== 3 ||
                        gl.getVertexAttrib(location,gl.VERTEX_ATTRIB_ARRAY_STRIDE) !== 12)
                        throw Error("Expected three packed SD words");
                    return [gl.getVertexAttrib(location,gl.VERTEX_ATTRIB_ARRAY_SIZE),
                        gl.getVertexAttrib(location,gl.VERTEX_ATTRIB_ARRAY_STRIDE),
                        gl.getVertexAttribOffset(location,gl.VERTEX_ATTRIB_ARRAY_POINTER)];
                });
                window.traceKey = null;
            }
        """)
    marker = "drawSceneryCommand(layouts.get(buffer), modelInfoTexture, offsetX, offsetZ, commands);"
    assert source.count(marker) == 1
    source = source.replace(marker, """
        for (const command of commands) {
            window.nativeInstanceCount = Math.max(window.nativeInstanceCount ?? 0, command.instanceCount);
        }
        const selected = commands.flatMap(command => {
            if (!window.omit?.loc || window.omit.key !== key || command.instanceCount !== 1) return [command];
            const segment = command.segments?.find(segment => segment.span.start === window.omit.first * 9);
            if (!segment) return [command];
            window.nativeLocSuppressed = true;
            const end = command.offset + command.elements * 4;
            const after = segment.offset + segment.elements * 4;
            return [[command.offset, segment.offset], [after, end]]
                .filter(([start, stop]) => stop > start)
                .map(([start, stop]) => ({...command, offset: start, elements: (stop - start) / 4}));
        });
        window.nativeIndexedSubmissions = (window.nativeIndexedSubmissions ?? 0)
            + (drawBackend.supportsMultiDraw ? Number(selected.length > 0) : selected.length);
        if (selected.length) drawSceneryCommand(layouts.get(buffer), modelInfoTexture, offsetX, offsetZ, selected);
        """)
    source = source.replace("for (const track of square.locTracks) {", """
        for (const track of square.locTracks) {
            if (track.id === 24970 && window.hideFire) continue;
        """)
    marker = "const grounding = slot ?? actorGrounding(actor, offset,"
    assert source.count(marker) == 1
    source = source.replace(marker, "if (npcMesh && actor.id === 7 && window.hideNpc) return;\n" + marker)
    marker = "function draw(now, level) {"
    assert source.count(marker) == 1
    source = source.replace(marker, """
        const probeCamera = {...controls.orbit};
        window.setTerrainProbeCamera = yawOffset => Object.assign(controls.orbit,
            {...probeCamera, yaw: probeCamera.yaw + (yawOffset ?? 0)});
        window.fixtureMapFileIndex = renderer.osrsClient.mapFileIndex;
        window.fixtureSquareDrawnAt = (x, z) => !instanceHost.instance && mapManager.isSquareDrawnAt(x, z);
        window.traceSceneryVisibility = async controls => {
            const {sceneryRangeVisible, useLodRange} = await import("/render/SceneryVisibility.js");
            const square = drawnMeshes().get("50,50");
            if (!square || !drawnSources().has("50,50")) throw Error("The target square must be resident and active");
            return controls.map(({chunk, vertices, alpha, x, start, end}) => {
                const groups = alpha ? square.sceneryDrawRangesAlpha : square.sceneryDrawRanges;
                const range = groups.lod.find(range =>
                    range.chunk[0] === chunk[0] && range.chunk[1] === chunk[1] &&
                    range.native.elements * range.native.instanceCount === vertices);
                if (!range) throw Error("Missing TSPS-sized scenery range: " + JSON.stringify({chunk, vertices, alpha}));
                const tiles = Array.from({length: end - start + 1}, (_, i) => start + i);
                const eligible = order => order.filter(y => {
                    const point = {x: x + 0.5, y: y + 0.5};
                    return useLodRange(range, square, point, 23) &&
                        sceneryRangeVisible(range, square, point, 25, () => true);
                });
                return {towards: eligible(tiles), away: eligible(tiles.reverse())};
            });
        };
        window.capturePlayer = key => {
            const base = playerRenderer.resolveRenderableAppearance(local);
            if (base?.appearance !== key) return;
            draw(1000, renderer.getPlayerRawPlane());
            return canvas.toDataURL();
        };
        window.npcOwnerCapture = () => {
            const bundles = [...installedNpcBundles()].filter(b => b.instances.some(n => n.id === 7));
            if (bundles.length !== 1 || !bundles[0].template.buffer) return;
            const result = [];
            const now = performance.now();
            for (const hide of [false,true,false]) {
                window.hideNpc = hide;
                draw(now, renderer.getPlayerRawPlane());
                result.push(canvas.toDataURL());
            }
            return result;
        };
        window.fireCapture = epoch => {
            const track = [...drawnMeshes().values()].flatMap(s => s.locTracks).find(t => t.id === 24970);
            if (track?.frames.length !== 16 || track.timeline.duration !== 500) throw Error("Unexpected fireplace poses: "+track?.frames.length);
            const t = epoch ?? track.started;
            const capture = (time, hide) => {
                window.hideFire = hide;
                draw(time, renderer.getPlayerRawPlane());
                return canvas.toDataURL();
            };
            const times = [t+1, t+141];
            const poses = times.map(time => [capture(time,false), capture(time,true)]);
            window.hideFire = false;
            return {started:track.started, key:track.key, frames:track.frames.length, poses};
        };
        window.locRange = ([x,z], rotation) => {
            const square = mapManager.getMapForWorldTile(x, z);
            const key = [square.x >> 6, square.z >> 6].join(",");
            const loc = square.staticLocRanges.find(r => r.id === 1187 && r.x === x && r.z === z);
            if (!loc || loc.rotation !== rotation || loc.sizeX !== 1 || loc.sizeY !== 1 || loc.count !== 174)
                throw Error("Unexpected static placement: "+JSON.stringify(loc));
            window.traceKey = key;
            return {...loc, key, loc:true, first:square.terrainEnd/9 + loc.first,
                nativeUploadBytes:square.nativeScenery?.bytes ?? 0};
        };
        window.tileRange = ([x,y], waterFaces = 0, plane) => {
            const square = mapManager.getMapForWorldTile(x, y);
            const key = [square.x >> 6, square.z >> 6].join(",");
            // Inspect the actual packed GPU buffers before suppressing a tile.
            function read(buffer) {
                gl.bindBuffer(gl.COPY_READ_BUFFER, buffer);
                const words = new Uint32Array(gl.getBufferParameter(gl.COPY_READ_BUFFER, gl.BUFFER_SIZE) / 4);
                gl.getBufferSubData(gl.COPY_READ_BUFFER, 0, words);
                gl.bindBuffer(gl.COPY_READ_BUFFER, null);
                return words;
            }
            const vertices = read(square.terrainBuffer), indices = read(square.indexBuffer);
            const end = square.drawRanges.reduce((n, r) => Math.max(n, r.offset / 4 + r.elements), 0);
            const coord = (i, axis) => (vertices[indices[i] * 3 + axis] >>> 17) - 16384;
            const tile = (i, axis) => Math.floor((coord(i,axis)+coord(i+1,axis)+coord(i+2,axis))/384);
            const hits = [];
            let water = 0;
            for (let i=0; i<end; i+=3) {
                if (tile(i,0) !== x - square.x || tile(i,2) !== y - square.z) continue;
                if (plane !== undefined && !square.drawRanges.some(r =>
                    r.batchKey === plane && r.offset/4 <= i && i < r.offset/4 + r.elements)) continue;
                if (waterFaces && vertices[indices[i]*3+1] >>> 31) water++;
                else hits.push(i);
            }
            const expected = waterFaces ? 3 - waterFaces : 2;
            if (water !== waterFaces || hits.length !== expected || hits.some((start,i)=>start !== hits[0]+i*3))
                throw Error("Tile faces: "+hits+"; textured: "+water);
            if (waterFaces) {
                renderer.osrsClient.cameraViewport.setZoom(128, 128);
                Object.assign(controls.orbit, {yaw:0,pitch:1.56});
            }
            window.traceKey = key;
            return {key, first:hits[0], count:hits.length*3, indexOffsetBytes:hits[0]*4,
                batchIndices:square.indexCount, terrainUploadBytes:square.terrainBytes+square.indexCount*4};
        };
        window.captureInstanceRoofs = () => {
            const square = mapManager.getMapForWorldTile(3212, 3204);
            const floor = square.drawRanges.filter(range => range.planeCullLevel > 0);
            // Expected origins, heights and counts from TSPS SceneBuilder -> getSceneLocs
            // -> getModelFacesFiltered at 066ce66f, using cache 2796 and the same templates.
            const placements = [];
            for (const [id, x, z, logical, packed, plane, height, sceneX, sceneZ, count] of [
                [1924, 3218, 3205, 2, 140, 2, -720, 411968, 410304, 12],
                [3007, 3209, 3215, 0, 0, 0, -240, 410816, 411584, 24],
                [744, 3227, 3205, 1, 10, 0, -1248, 413184, 410304, 1350],
            ]) {
                const loc = square.instanceLocs.get(`${x - square.x},${z - square.z},${logical},${id},${packed}`);
                const range = square.staticLocRanges.find(r => r.id === id && r.x === x && r.z === z);
                const [px, pz] = loc?.parts[0] ?? [];
                if (loc?.planeCullLevel !== plane || -128 * (loc.groundY + 1.5) !== height ||
                    px + square.x * 128 !== sceneX || pz + square.z * 128 !== sceneZ || range?.count !== count)
                    throw Error("Instance placement differs from TSPS: " + JSON.stringify({id, loc, range}));
                placements.push({id, x, z, plane, count});
            }
            const floorPlanes = [...new Set(floor.map(range => range.planeCullLevel))];
            const fireplacePlanes = square.locTracks.filter(track => track.id === 24970)
                .map(track => track.planeCullLevel).sort();
            if (floorPlanes.join(",") !== "1" || fireplacePlanes.join(",") !== "0,1")
                throw Error("Incorrect instance terrain or animation planes");
            // Observe from outside the roof tile and above the stock LOS pitch threshold.
            const position = local;
            const pitch = controls.orbit.pitch;
            const roofsHidden = renderer.osrsClient.roofsHidden;
            try {
                local = {...position, x: 3216, z: 3208, from: undefined, path: undefined};
                controls.orbit.pitch = 1.25;
                const frames = [false, true, false].map(hidden => {
                    renderer.osrsClient.setRoofsHidden(hidden);
                    draw(5000, renderer.getPlayerRawPlane());
                    return {plane: renderer.roofPlaneLimit, url: canvas.toDataURL()};
                });
                return {frames, placements, floorPlanes, fireplacePlanes};
            } finally {
                local = position;
                controls.orbit.pitch = pitch;
                renderer.osrsClient.setRoofsHidden(roofsHidden);
            }
        };
        window.timeDraw = async () => {
            const ext = gl.getExtension("EXT_disjoint_timer_query_webgl2");
            const query = ext && gl.createQuery();
            const samples = [];
            gl.finish();
            if (query) gl.beginQuery(ext.TIME_ELAPSED_EXT, query);
            for (let i=0; i<8; i++) {
                const start = performance.now();
                draw(5000, renderer.getPlayerRawPlane());
                samples.push(performance.now()-start);
            }
            if (query) gl.endQuery(ext.TIME_ELAPSED_EXT);
            const start = performance.now();
            gl.finish();
            const finishMs = performance.now()-start;
            let gpuMs = null;
            if (query) {
                for (let i=0;i<500 && !gl.getQueryParameter(query,gl.QUERY_RESULT_AVAILABLE);i++)
                    await new Promise(resolve => setTimeout(resolve,10));
                if (gl.getQueryParameter(query,gl.QUERY_RESULT_AVAILABLE) && !gl.getParameter(ext.GPU_DISJOINT_EXT))
                    gpuMs = gl.getQueryParameter(query,gl.QUERY_RESULT)/8e6;
                gl.deleteQuery(query);
            }
            return {submitMs:samples.sort((a,b)=>a-b)[4], finishMs, gpuMs};
        };
        window.captureTile = (omit, pixelsOnly = false) => {
            window.omit = omit;
            draw(5000, renderer.getPlayerRawPlane());
            const pixels = new Uint8Array(canvas.width * canvas.height * 4);
            gl.readPixels(0, 0, canvas.width, canvas.height, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
            return pixelsOnly ? pixels : {pixels, url: canvas.toDataURL()};
        };
        // Only omit the two terrain triangles on the decoration's own plane.
        // A complete floor must give the same frame with and without them.
        window.checkFittedFloors = ([tiles, plane, control]) => {
            let views = 0, reproduced = false;
            for (const [x, z] of tiles) {
                const range = tileRange([x, z], 0, plane);
                const cameras = control ? [[128, 1.4]] :
                    [[128, 0.5], [128, 1], [128, 1.4], [512, 0.33], [896, 1.2]];
                for (const [zoom, pitch] of cameras) {
                    renderer.osrsClient.cameraViewport.setZoom(zoom, zoom);
                    for (let i = 0; i < (control ? 1 : 8); i++) {
                        Object.assign(controls.orbit, {yaw: i * Math.PI / 4, pitch});
                        const normal = captureTile(null, true);
                        const omit = {...range};
                        const hidden = captureTile(omit, true);
                        const restored = captureTile(null, true);
                        if (!omit.suppressed) throw Error("Missing backing terrain " + [x,z,plane]);
                        for (let j = 0; j < normal.length; j++) {
                            if (normal[j] !== restored[j]) throw Error("Floor did not restore");
                            if (normal[j] === hidden[j]) continue;
                            if (!control) throw Error("Terrain visible at " + [x,z,plane,zoom,pitch,i]);
                            reproduced = true;
                        }
                        views++;
                    }
                }
            }
            if (control && !reproduced) throw Error("Missing terrain intersection control");
            return views;
        };
        """ + marker)
    route.fulfill(response=response, body=source)


def capture_tile(page, output, name, tile, rotation=None, water_faces=0):
    tile_range = (page.evaluate("([tile,water]) => tileRange(tile,water)", [tile, water_faces]) if rotation is None else
                  page.evaluate("([tile,rot]) => locRange(tile,rot)", [tile, rotation]))
    result = page.evaluate("""range => {
        window.nativeIndexedSubmissions = 0;
        window.nativeLocSuppressed = false;
        window.nativeInstanceCount = 0;
        const drawn = window.captureTile(null);
        const nativeIndexedSubmissions = window.nativeIndexedSubmissions;
        const frames = [drawn, window.captureTile(range), window.captureTile(null)];
        const canvas = document.querySelector("#map") ?? document.querySelector("canvas");
        let count=0, nearWhite=0, left=canvas.width, top=canvas.height, right=-1, bottom=-1;
        for (let i=0; i<frames[0].pixels.length; i+=4) {
            const pixel = frames[0].pixels.subarray(i,i+4);
            if (pixel.some((v,j)=>v!==frames[2].pixels[i+j])) throw Error('restore mismatch');
            if (pixel.every((v,j)=>v===frames[1].pixels[i+j])) continue;
            const x=(i/4)%canvas.width, y=canvas.height-1-Math.floor(i/4/canvas.width);
            if (pixel[0] >= 220 && pixel[1] >= 220 && pixel[2] >= 220) nearWhite++;
            count++; left=Math.min(left,x); top=Math.min(top,y);
            right=Math.max(right,x); bottom=Math.max(bottom,y);
        }
        const nativeLocSuppressed = window.nativeLocSuppressed ?? false;
        const nativeInstanceCount = window.nativeInstanceCount ?? 0;
        window.nativeIndexedSubmissions = 0;
        window.nativeLocSuppressed = false;
        window.nativeInstanceCount = 0;
        return {urls:frames.map(f=>f.url), count, nativeLocSuppressed, nativeInstanceCount, nativeIndexedSubmissions, nearWhite, bounds:[left,top,right,bottom], attributes:window.terrainDrawState};
    }""", tile_range)
    for state, url in zip(("drawn", "suppressed", "restored"), result.pop("urls")):
        image = base64.b64decode(url.split(",")[1])
        (output / f"{name}-{state}.png").write_bytes(image)
        if state == "drawn":
            result["sha256"] = sha256(image).hexdigest()
    if (name == "ordinary" or water_faces) and result["nearWhite"]:
        raise AssertionError(f"{name} has {result['nearWhite']} near-white pixels")
    if tile_range.get("loc") and not result["nativeLocSuppressed"]:
        raise AssertionError(f"{name} did not use the indexed scenery draw")
    if not result["count"]:
        raise RuntimeError("Suppressing the selected draw range did not change the frame")
    timing = page.evaluate("timeDraw()")
    print(json.dumps(dict(scene=name, world=tile, indexRange=tile_range, **result, **timing)), flush=True)


def capture_cold_instance(browser, port, output, requests, smooth_terrain):
    # A fresh page with a real login UI and cache server. Replay only the game socket.
    page = browser.new_page()
    page.route("**/scene.js", renderer_probe)
    start = len(requests)
    sockets = []
    destination = {"x": 6436, "z": 36, "level": 0}
    def packet(kind, data):
        return {"type": kind, "bytes": base64.b64encode(data).decode()}
    def zone(x, y, plane):
        return (401, 400, 0, 0) if (x, y, plane) == (804, 4, 0) else None
    def connect(ws):
        sockets.append(ws)
        def login(message):
            assert json.loads(message)["type"] == "login"
            ws.send(json.dumps(dict(type="login_ok", username="Terrain", position=destination)))
            rebuild = rebuild_region(6436, 36, zone)[1]
            packets = [
                packet("rebuild_region", rebuild),
                packet("if_open_top", interface_output.open_top(161)[1]),
                packet("if_open_sub", interface_codecs.open_sub(162, 161, 96, 1)),
                packet("if_open_sub", interface_codecs.open_sub(163, 161, 93, 1)),
            ]
            ws.send(json.dumps(dict(type="tick", tick=1, position=destination, serverPackets=packets)))
        ws.on_message(login)
        ws.send(json.dumps(dict(type="welcome", protocol=1, revision=CURRENT_REVISION)))
    page.route_web_socket("**/game", connect)
    page.goto(f"http://127.0.0.1:{port}/?smoothTerrain={int(smooth_terrain)}")
    page.locator("#play").click(timeout=120_000)
    page.locator("#username").fill("Terrain")
    page.locator("#password").fill("terrain-fixture")
    page.locator("[type=submit]").click()
    page.locator("#session").wait_for(state="visible", timeout=120_000)
    page.wait_for_function("document.querySelector('#map').width > 1")
    assert page.evaluate("""async pos => {
        const {hasLoginMapSquare} = await import("/game/MapManager.js");
        if (!window.fixtureMapFileIndex) throw Error("Map index was not exposed by the scene fixture");
        return !hasLoginMapSquare(pos, window.fixtureMapFileIndex);
    }""", destination), "Fixture destination unexpectedly has an ordinary cache group"
    capture_tile(page, output, "cold-instance", [6436, 34])
    square_reads = [url for url in requests[start:] if re.fullmatch(r"/scene/\d+/\d+\.json", url.partition("?")[0])]
    assert not square_reads, f"Ordinary squares requested during cold instance entry: {square_reads}"

    home = {"x": 3212, "z": 3204, "level": 0}
    normal = rebuild_normal(3212, 3204)[1]
    sockets[0].send(json.dumps(dict(type="tick", tick=2, position=home,
                                    serverPackets=[packet("rebuild_normal", normal)])))
    page.wait_for_function("""() => {
        if (!window.fixtureSquareDrawnAt?.(3212, 3204)) return false;
        try { return tileRange([3212,3202]).count === 6; } catch { return false; }
    }""", timeout=120_000)
    capture_tile(page, output, "cold-instance-exit", [3212, 3202])
    page.close()


def open_terrain_page(browser, port, smooth_terrain, tile, level=0, *, unfitted=False):
    page = browser.new_page()
    page.on("pageerror", lambda error: print(error, flush=True))
    page.on("console", lambda msg: print(msg.text, flush=True) if msg.type in ("error", "warning") else None)
    page.route("**/scene.js", renderer_probe)
    if unfitted:
        page.route("**/render/loc/FloorDecorationFit.js*", lambda route: route.fulfill(
            content_type="text/javascript", body="export function fitFloorDecoration(model) { return model; }"))
    page.goto(f"http://127.0.0.1:{port}/scene/manifest.json?indices&smoothTerrain={int(smooth_terrain)}")
    page.evaluate("""async ([x,z,level]) => {
        document.body.innerHTML = '<div id="game-host"></div>';
        const {OsrsClient} = await import('/game/OsrsClient.js');
        const {pickRendererType} = await import('/game/GameRenderers.js');
        const {loadClientManifest} = await import('/game/Caches.js');
        const {Canvas} = await import('/ui/Canvas.js');
        const host = document.querySelector("#game-host");
        host.style.width = "800px";
        host.style.height = "600px";
        const rendererType = await pickRendererType();
        if (!rendererType) throw Error("No renderers available");
        const client = window.client = new OsrsClient(undefined, {rendererType});
        const viewport = client.worldRenderer;
        Canvas(host, viewport);
        await client.initCache(await loadClientManifest());
        viewport.initCache();
        const renderer = await viewport.loadScene({x,z,level}, new AbortController().signal, {});
        const load = renderer.loadInstanceScene.bind(renderer);
        renderer.loadInstanceScene = (...args) => window.pendingInstall = load(...args);
        client.setRenderer(renderer);
        await renderer.waitForInitialWorld();
    }""", [*tile, level])
    return page


def capture(cache, output, chromium, smooth_terrain=False):
    output.mkdir(exist_ok=True, parents=True)
    requests = []
    with cache_server(cache, requests) as port, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=chromium,
            args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        page = open_terrain_page(browser, port, smooth_terrain, [3212, 3204])
        assert not any(re.match(r"/scene/\d+/\d+\.json", url) for url in requests)
        assert f"/scene/cache/{CACHE_ID}/5/12850.dat2" in requests
        assert f"/scene/cache/{CACHE_ID}/7/1610.dat2" in requests
        # Cache 2796 and TSPS 066ce66f. Compare stock range eligibility with a
        # resident square before camera/frustum and pixel tests. Bush 1124's
        # transparent texture 8 must have its own bounds alongside wall 1902.
        controls = [
            dict(chunk=[24, 0], vertices=1659, alpha=False, x=3227, start=3173, end=3178, expected=[3176]),
            dict(chunk=[24, 0], vertices=96, alpha=True, x=3230, start=3173, end=3178, expected=[3175, 3176]),
            dict(chunk=[0, 40], vertices=1179, alpha=False, x=3200, start=3212, end=3218, expected=[3215, 3216]),
            dict(chunk=[0, 40], vertices=738, alpha=True, x=3200, start=3212, end=3218, expected=[3214, 3215, 3216]),
        ]
        traces = page.evaluate("cases => traceSceneryVisibility(cases)", controls)
        for case, trace in zip(controls, traces, strict=True):
            assert trace == {"towards": case["expected"], "away": case["expected"][::-1]}, (case, trace)
        print(json.dumps({"cache": CACHE_ID, "sceneryVisibility": traces}), flush=True)
        # Rune platebody 1127 hides the torso and arms. Fire cape 6570 supplies
        # textured faces. Compare the two appearances at the same draw time.
        from io import BytesIO
        from PIL import Image, ImageChops
        gear = "1163,6570,1725,4151,1127,1187,-1,1079,-1,7462,11840,-1"
        def equip(key):
            page.evaluate("""key => client.renderer.update({id:0, x:3212, z:3204, level:0, equipment:key})""", key)
            page.wait_for_function("key => !!capturePlayer(key)", arg=key, timeout=120_000)

        equip("default")
        equip(gear)
        # Take all frames in one task so streamed scenery cannot change between draws.
        urls = page.evaluate("""gear => ["default", gear, "default"].map(key => {
            client.renderer.update({id:0, x:3212, z:3204, level:0, equipment:key});
            return capturePlayer(key);
        })""", gear)
        player_frames = []
        for url in urls:
            png = base64.b64decode(url.split(",")[1])
            (output / f"player-{len(player_frames)}.png").write_bytes(png)
            player_frames.append(Image.open(BytesIO(png)).convert("RGB"))
        assert ImageChops.difference(player_frames[0], player_frames[1]).getbbox(), "Equipment did not change visible pixels"
        assert not ImageChops.difference(player_frames[0], player_frames[2]).getbbox(), "Unequipping failed to restore the player"
        assert f"/scene/cache/{CACHE_ID}/2/10.dat2" in requests
        assert not any(re.match(r"/scene/player/(?:default|[-0-9,]+)(?:~|\.json)", url) for url in requests)
        assert not any(url.startswith(("/scene/player/seq/", "/scene/player/frames/", "/scene/player/skeletal/"))
                       for url in requests)

        for name, rotation, tile in [("ordinary", None, [3212,3202]), ("instance", 0, [3212,3202]),
                                    ("rotated", 1, [3210,3203]), ("returned", None, [3212,3202])]:
            if name != "ordinary":
                if rotation is None:
                    kind, data = "rebuild_normal", rebuild_normal(3212,3204)[1]
                else:
                    def lookup(x,y,level):
                        return (401,400,0,rotation) if (x,y,level) == (401,400,0) else None
                    kind, data = "rebuild_region", rebuild_region(3212,3204,lookup)[1]
                page.evaluate("""async packet => {
                    window.pendingInstall = undefined;
                    client.applyServerPacket(packet, performance.now(), 0);
                    await window.pendingInstall;
                }""", {"type":kind, "bytes":base64.b64encode(data).decode()})
                if rotation is None:
                    page.wait_for_function("() => !client.renderer.instanceActive && fixtureSquareDrawnAt(3212,3204)")
            capture_tile(page, output, name, tile)
            if rotation is not None:
                # The rotated castle wall is between the default camera and the flower.
                if rotation == 1:
                    page.evaluate("() => setTerrainProbeCamera(Math.PI)")
                capture_tile(page, output, name + "-loc", [3214,3203] if rotation == 0 else [3211,3201], rotation)
                if rotation == 1:
                    page.evaluate("() => setTerrainProbeCamera()")
        def fireplace_chunk(x, y, level):
            return (400, 402, 0, 2) if (x, y, level) == (401, 400, 0) else None

        fire = rebuild_region(3212, 3204, fireplace_chunk)[1]
        packet = {"type": "rebuild_region", "bytes": base64.b64encode(fire).decode()}
        previous = None
        for stage in ("installed", "replaced"):
            page.evaluate("""async p => {
                client.applyServerPacket(p, performance.now(), 0);
                await window.pendingInstall;
            }""", packet)
            result = page.evaluate("epoch => fireCapture(epoch)", previous and previous["started"])
            masks = []
            for i, pair in enumerate(result.pop("poses")):
                images = []
                for name, url in zip(("drawn", "hidden"), pair):
                    data = base64.b64decode(url.split(",")[1])
                    (output / f"fireplace-{stage}-{i}-{name}.png").write_bytes(data)
                    images.append(Image.open(BytesIO(data)).convert("RGB"))
                masks.append(ImageChops.difference(*images))
            pixels = [sum(pixel != (0,0,0) for pixel in mask.getdata()) for mask in masks]
            delta = ImageChops.difference(*masks)
            assert min(pixels) > 0 and delta.getbbox(), "Fireplace poses must differ visibly"
            result["masks"] = [sha256(m.tobytes()).hexdigest() for m in masks]
            assert previous is None or previous == result, "Replacement restarted or changed playback"
            print(json.dumps(dict(stage=stage, fireplace=result, pixels=pixels, delta=delta.getbbox())), flush=True)
            previous = result
        def roof_chunks(x, y, level):
            if (x, y) == (402, 400):
                return 401, 405, level, 1
            if (x, y) == (401, 400) and level <= 1:
                return 400, 402, 0, 2
            if (x, y) == (403, 400) and level <= 2:
                return 423, 404, level, 1
            if (x, y) == (401, 401) and level <= 1:
                return 405, 403, level, 1
            return None

        roof_packet = {"type": "rebuild_region", "bytes": base64.b64encode(
            rebuild_region(3212, 3204, roof_chunks)[1]).decode()}
        for stage in ("entry", "replacement", "reentry"):
            if stage == "reentry":
                normal = {"type": "rebuild_normal", "bytes": base64.b64encode(
                    rebuild_normal(3212, 3204)[1]).decode()}
                page.evaluate("p => client.applyServerPacket(p, performance.now(), 0)", normal)
                page.wait_for_function("() => !client.renderer.instanceActive && fixtureSquareDrawnAt(3212,3204)")
            page.evaluate("""async p => {
                client.applyServerPacket(p, performance.now(), 0);
                await window.pendingInstall;
            }""", roof_packet)
            capture = page.evaluate("() => captureInstanceRoofs()")
            frames = capture.pop("frames")
            assert [frame["plane"] for frame in frames] == [3, 0, 3], [frame["plane"] for frame in frames]
            images = []
            for state, frame in zip(("shown", "hidden", "restored"), frames):
                data = base64.b64decode(frame["url"].split(",")[1])
                (output / f"instance-roof-{stage}-{state}.png").write_bytes(data)
                images.append(Image.open(BytesIO(data)).convert("RGB"))
            changed = ImageChops.difference(images[0], images[1]).getbbox()
            assert changed and not ImageChops.difference(images[0], images[2]).getbbox()
            print(json.dumps(dict(stage=stage, instanceRoof=capture, changed=changed)), flush=True)
        page.evaluate("""async p => {
            client.applyServerPacket(p, performance.now(), 0);
            await window.pendingInstall;
            client.setRoofsHidden(true);
        }""", packet)

        # The root actor exists before the replacement and remains live through exit.
        page.evaluate("""() => {
            const now = performance.now();
            client.applyNpcInfoFrame({spawns:[{npcId:7,typeId:2790,tileX:3211,tileY:3202,
                level:0,rot:0,teleport:true}],movements:[],removals:[],updateBlocks:new Map()},now,1);
            const visible = client.npcEcs.visibleNpcs([{id:7,type:2790,baseType:2790}],now);
            client.renderer.updateNpcs(new Map(visible.map(n => [n.id,n])),now);
            window.npcSpawn = visible[0].spawn;
        }""")
        normal = rebuild_normal(3212,3204)[1]
        for stage, rebuild in [("instance", None), ("replacement", packet),
                               ("exit", {"type":"rebuild_normal","bytes":base64.b64encode(normal).decode()}),
                               ("reentry", packet)]:
            if rebuild:
                page.evaluate("""async packet => {
                    client.applyServerPacket(packet, performance.now(), 2);
                    await client.renderer.waitForInitialWorld();
                }""", rebuild)
            owner = page.evaluate("""() => {
                const npc = client.npcEcs.actors.get(7);
                if (npc.spawn !== npcSpawn) throw Error("Live NPC replaced during ownership change");
                return npc.ownerMapId ?? null;
            }""")
            # The single owner starts six zones southwest of the packet centre.
            root_id = (((3212 >> 3) - 6) >> 3) << 8 | (((3204 >> 3) - 6) >> 3)
            assert owner == (None if stage == "exit" else root_id)
            frames = page.wait_for_function("() => npcOwnerCapture()", timeout=120_000).json_value()
            images = []
            for name, url in zip(("drawn","hidden","restored"), frames):
                data = base64.b64decode(url.split(",")[1])
                (output / f"npc-owner-{stage}-{name}.png").write_bytes(data)
                images.append(Image.open(BytesIO(data)).convert("RGB"))
            assert not ImageChops.difference(images[0],images[2]).getbbox()
            difference = ImageChops.difference(images[0],images[1])
            assert difference.getbbox(), "Rehomed NPC did not contribute visible pixels"
            print(json.dumps(dict(npcOwner=owner,stage=stage,npcPixels=sum(
                pixel != (0,0,0) for pixel in difference.getdata()))),flush=True)
        # Start a renderer-owned replacement before REBUILD_NORMAL arrives with
        # ordinary client state. The pending install must never reclaim the scene.
        normal_packet = {"type": "rebuild_normal", "bytes": base64.b64encode(normal).decode()}
        page.evaluate("""async ([region, normal]) => {
            client.applyServerPacket(region, performance.now(), 3);
            const replacing = window.pendingInstall;
            client.clientState.inInstance = false;
            if (!client.renderer.instanceActive) throw Error("Replacement should be active");
            client.applyServerPacket(normal, performance.now(), 4);
            if (client.renderer.instanceActive) throw Error("Normal rebuild retained instance");
            await replacing;
            await client.renderer.waitForInitialWorld();
            if (client.renderer.instanceActive || client.npcEcs.actors.get(7).ownerMapId != null)
                throw Error("Cancelled replacement reclaimed the scene");
        }""", [packet, normal_packet])
        page.wait_for_function("() => !client.renderer.instanceActive && fixtureSquareDrawnAt(3212,3204)")
        capture_tile(page, output, "cancelled-replacement-exit", [3212, 3202])
        page.close()
        capture_cold_instance(browser, port, output, requests, smooth_terrain)
        for center, level, tiles in [
            ([1860, 5241], 0, [[1860, 5242], [1859, 5243]]),
            ([3311, 6066], 2, [[3311, 6068], [3312, 6064]]),
            ([1759, 3790], 0, [[1759, 3789], [1759, 3790], [1759, 3791]]),
        ]:
            for control in (True, False):
                page = open_terrain_page(browser, port, smooth_terrain, center, level, unfitted=control)
                views = page.evaluate("args => checkFittedFloors(args)", [tiles, level, control])
                assert views == len(tiles) * (1 if control else 40)
                print(json.dumps(dict(floorTiles=tiles, plane=level, unfitted=control, views=views)), flush=True)
                page.close()
        for tile, water_faces in [([3247, 3165], 2), ([3228, 3272], 1)]:
            page = open_terrain_page(browser, port, smooth_terrain, tile)
            capture_tile(page, output, f"shoreline-{tile[0]}-{tile[1]}", tile, water_faces=water_faces)
            page.close()
        legacy_metadata = {"/scene/player/animation-indices.json", "/scene/renderer-assets.json",
                           "/scene/loc/instance-types.json", "/scene/loc/sizes.json", "/scene/floor-materials.json"}
        assert not legacy_metadata.intersection(requests)
        assert not any(re.match(r"/scene/\d+/\d+\.json", url) for url in requests)




if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--chromium")
    parser.add_argument("--smooth-terrain", action="store_true")
    args = parser.parse_args()
    capture(args.cache, args.output, args.chromium, args.smooth_terrain)
