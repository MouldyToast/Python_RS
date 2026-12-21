"""Run from the repository root: python -m tools.profile_npc_poses --cache PATH.

Uses an isolated local game server, a fresh browser profile and a test player.
Install Playwright for Python and Chromium, or pass --chromium PATH.
"""
import argparse
import asyncio
from contextlib import nullcontext, suppress
from pathlib import Path
import re
from unittest.mock import patch
from uuid import uuid4

from playwright.async_api import async_playwright

from engine.game.npc_display import show_sequence
from api.account.loader.account_loader import AccountLoader
from engine.game.npc_world import NpcWorld
from net.browser_server import CacheScenes
from web.__main__ import run


def instrument(source, before, replacement):
    if source.count(before) != 1:
        raise ValueError(f"Expected one renderer instrumentation point for {before!r}")
    return source.replace(before, replacement)


async def observe(route):
    response = await route.fetch()
    source = await response.text()
    if route.request.url.endswith("/game/OsrsClientApp.js"):
        token = "actors.set(npc.id,"
        source = instrument(source, token, """
            const probe = window.poseProbe;
            if (probe && npc.id === probe.slot && probe.start === undefined &&
                (probe.phase === "idle" ||
                 (probe.phase === "walk" && npc.stepId !== visibleNpcs.get(npc.id)?.stepId) ||
                 (probe.phase === "combat" && npc.action?.seqId === probe.attackSequence))) {
                probe.start = receivedAt;
                probe.type = npc.type;
                probe.decoded = performance.now();
            }
            """ + token)
    elif route.request.url.endswith("/npc.js"):
        token = "const match = exact.get(npc);"
        source = instrument(source, token, token + """
            const pair = window.pairProbe;
            if (pair?.slots.includes(npc.id) && match?.pose === pose) {
                pair.exact.set(npc.id, {now, index: npc.sequenceTrack.frameIndex, key: match.key});
            }
            """)
    elif route.request.url.endswith("/NpcPoseJob.js"):
        token = "const { actor, type, layers, indices, frameIds, skeletalId } = payload;"
        source = instrument(source, token, token + " const started = performance.now();")
        token = "return this.disposed ? undefined : result;"
        source = instrument(source, token, """
            result.cacheGroups = performance.getEntriesByType("resource")
                .filter(entry => entry.responseEnd >= started && entry.name.includes("/scene/cache/"))
                .map(entry => [new URL(entry.name).pathname.split("/").slice(-2).join("/"),
                    Math.round(entry.responseEnd - started)]);
            """ + token)
    elif route.request.url.endswith("/AsyncNpcPoseCache.js"):
        token = "function enqueue(entry, track, name, index, actor, owner, now) {"
        source = instrument(source, token, """
            function queueOccupants() {
                return Array.from(queued, job => ({
                    type: job.type, name: job.name, index: job.index, priority: job.priority,
                    owners: Array.from(job.owners.values(), actor => [actor.id, actor.x, actor.z])
                }));
            }
            """ + token + """
            const probe = window.poseProbe;
            if (owner && probe?.slot === actor.id && probe.phase === name && probe.start !== undefined)
                probe.atFirstDemand ??= queueOccupants();
            """)
        token = "remove(newest);"
        source = instrument(source, token, """
            const probe = window.poseProbe;
            if (probe?.track === newest.track && !probe.ms &&
                Array.from(newest.owners.values()).some(owner => owner.id === probe.slot)) {
                probe.firstQueue ??= queueOccupants();
                (probe.capacityDrops ??= []).push({index: newest.index, order: newest.order,
                    at: Math.round(performance.now() - probe.start)});
            }
            """ + token)
        token = 'const geometries = await worker.loadNpcPose('
        source = instrument(source, token, """
            const probe = window.poseProbe;
            const tracing = probe?.phase === name && probe.track === track && probe.start !== undefined;
            const sent = performance.now();
            const watched = tracing && Array.from(selected.owners.values()).some(owner => owner.id === probe.slot);
            const attempt = watched && {index, order, sent: Math.round(sent - probe.start)};
            if (attempt && !probe.ms) (probe.attempts ??= []).push(attempt);
            if (watched) probe.firstDispatch ??= sent;
            """ + token)
        token = "if (geometries?.needsMaterials)"
        source = instrument(source, token, """
            if (attempt) {
                attempt.result = geometries?.needsMaterials ? "materials" : geometries?.busy ? "busy" : geometries ? "geometry" : "empty";
                attempt.returned = Math.round(performance.now() - probe.start);
                attempt.workerGroupResponses = geometries?.cacheGroups;
            }
            """ + token)
        token = "const buffer = uploadPose(geometry, opaqueEnd, type);"
        source = instrument(source, token, "const returned = performance.now(); " + token + """
            if (tracing) {
                probe.firstUpload ??= performance.now();
                probe.buffers.set(buffer, { index, order, sent, returned, uploaded: performance.now() });
            }
            """)
    else:
        for token, stage in (
            ("void loadNpc(type, entry);", "bindRequested"),
            ("if (model?.skipped) return;", "bindReturned"),
            ("uploadActor(entry.buffer, geometry, undefined, opaqueEnd, type);", "bindUpload"),
        ):
            source = instrument(source, token, f"""
                if (window.poseProbe?.type === type && window.poseProbe.start !== undefined)
                    window.poseProbe.{stage} ??= performance.now();
                """ + token)
        token = "completedNpcPoses.set(npc.spawn, { track, buffer, order });"
        source = instrument(source, token, """
            const published = window.poseProbe;
            if (published?.slot === npc.id && published.track === track) {
                const job = published.buffers?.get(buffer);
                const attempt = published.attempts?.find(item => item.order === job?.order);
                if (attempt) attempt.publishedOrder = order;
            }
            """ + token)
        token = "const ordered = [...nearest].sort"
        source = instrument(source, token, """
            const bindProbe = window.poseProbe;
            if (bindProbe?.phase === "idle" && nearest.has(bindProbe.type)) {
                bindProbe.bindEligible ??= performance.now();
                bindProbe.initialBindSlots ??= available;
            }
            """ + token)
        token = "if (!shouldRenderNpcFromMap(selection, npc)) continue;"
        source = instrument(source, token, """
            const eligibility = window.poseProbe;
            if (npc.id === eligibility?.slot && eligibility.start !== undefined && !eligibility.selection) {
                let losingNpcs = 0;
                for (const candidate of npcs.values()) {
                    if (!shouldRenderNpcFromMap(selection, candidate)) losingNpcs++;
                }
                eligibility.selection = {linked: npcs.size, losingNpcs};
            }
            """ + token)
        token = "const at = actorPosition(npc, now);"
        source = instrument(source, token, """
            const ownerProbe = window.poseProbe;
            if (ownerProbe?.crossSquare && ownerProbe.slot === npc.id) {
                const owner = square.square.join(",");
                (ownerProbe.owners ??= {})[owner] = true;
                if (ownerProbe.frame === now) ownerProbe.duplicate = true;
                ownerProbe.frame = now;
            }
            """ + token)
        token = "npcPoses.queue(actor, npcMesh, name, animation, movementTime, now);"
        source = instrument(source, token, """
            const timing = window.poseProbe;
            if (timing?.slot === actor.id && timing.phase === name && timing.start !== undefined) {
                timing.track = animation;
                timing.buffers ??= new WeakMap();
                timing.firstRequestedIndex ??= animation.poseIndices?.[movementTime.index] ?? movementTime.index;
                timing.beforeBindUpload ??= !npcMesh.buffer;
                timing.beforeBindModel ??= !npcMesh.materialsReady;
                timing.demand ??= performance.now();
            }
            """ + token + """
            if (timing?.slot === actor.id && timing.phase === name && timing.start !== undefined &&
                timing.ms === undefined && (timing.demands?.length ?? 0) < 12) {
                const index = animation.poseIndices?.[movementTime.index] ?? movementTime.index;
                const order = animation.jobs?.get(index)?.order;
                const last = timing.demands?.at(-1);
                if (!last || last.index !== index || last.order !== order)
                    (timing.demands ??= []).push({index, order, at: Math.round(performance.now() - timing.start)});
            }
            """)
        token = "function draw(now) {"
        source = instrument(source, token, token + """
            if (window.poseProbe) window.poseProbe.drawStart = performance.now();
            """)
        token = "const name = actor.movementName;"
        source = instrument(source, token, token + """
            const probeFrame = window.poseProbe;
            if (actor.id === probeFrame?.slot && probeFrame.phase === "walk" && probeFrame.start !== undefined) {
                const elapsed = performance.now() - probeFrame.start;
                if (elapsed < 1200) (probeFrame.draws ??= []).push([Math.round(elapsed), name]);
            }
            """)
        token = "function drawGroundedPose(layout, start = 0, end = count, painter)"
        source = instrument(source, token + " {", "let measuredPhase, measuredBuffer; " + token + """ {
            const culling = window.actorBackFaceCulling ??= {};
            const kind = npcMesh ? "npc" : "player";
            culling[kind] = (culling[kind] ?? true) && gl.isEnabled(gl.CULL_FACE);
            """)
        token = "drawPose(layouts.get(action.buffer), action.buffer);"
        source = instrument(source, token, 'if (action.bytes) measuredPhase = "combat"; ' + token)
        token = "drawPose(layouts.get(pose), pose);"
        source = instrument(source, token, """
            if (current || ready || fallback?.track === animation) { measuredPhase = name; measuredBuffer = pose; }
            """ + token)
        token = "gl.drawArrays(gl.TRIANGLES, start / 9, (end - start) / 9);"
        source = instrument(source, token, """
            const probe = window.poseProbe;
            const measure = probe && actor.id === probe.slot && measuredPhase === probe.phase &&
                probe.start !== undefined && probe.ms === undefined && !document.querySelector("#session").hidden;
            const drawBeforeBindModel = measure && !npcMesh?.materialsReady;
            const drawStart = probe?.drawStart;
            if (measure) probe.submissions = (probe.submissions ?? 0) + 1;
            const pair = window.pairProbe;
            const exact = pair?.exact.get(actor.id);
            const paired = !pair?.result && exact && exact.now === now && measuredPhase === "combat";
            const query = (measure || paired) && gl.createQuery();
            if (query) gl.beginQuery(gl.ANY_SAMPLES_PASSED, query);
            const submit = query && performance.now();
            """ + token + """
            if (query) {
                gl.endQuery(gl.ANY_SAMPLES_PASSED);
                const elapsed = performance.now() - probe.start;
                const check = () => {
                    if (!gl.getQueryParameter(query, gl.QUERY_RESULT_AVAILABLE)) return requestAnimationFrame(check);
                    const visible = gl.getQueryParameter(query, gl.QUERY_RESULT);
                    if (visible && paired) {
                        const frame = pair.draws.get(now) ?? {};
                        frame[actor.id] = exact;
                        pair.draws.set(now, frame);
                        const [a, b] = pair.slots.map(id => frame[id]);
                        if (a && b && a.index !== b.index && a.key !== b.key) pair.result = frame;
                    }
                    if (visible && measure && elapsed < (probe.ms ?? Infinity)) {
                        probe.ms = elapsed;
                        probe.textureLayers = [...(npcMesh?.layers ?? [])];
                        const timestamps = probe.buffers?.get(measuredBuffer);
                        if (probe.demand !== undefined) {
                            probe.stages = { drawBeforeBindModel: Number(drawBeforeBindModel),
                                packetToDemand: probe.demand - probe.start,
                                firstRequestedIndex: probe.firstRequestedIndex, demandBeforeBindModel: Number(probe.beforeBindModel),
                                demandBeforeBindUpload: Number(probe.beforeBindUpload) };
                        }
                        if (timestamps) {
                            probe.stages = { ...probe.stages,
                                drawnIndex: timestamps.index, drawnOrder: timestamps.order,
                                demandToFirstDispatch: probe.firstDispatch - probe.demand,
                                ...(probe.initialBindSlots !== undefined ? {initialBindSlots: probe.initialBindSlots} : {}),
                                ...Object.fromEntries(["decoded", "bindEligible", "bindRequested", "bindReturned", "bindUpload"]
                                    .filter(key => probe[key] !== undefined)
                                    .map(key => [key + "FromPacket", probe[key] - probe.start])),
                                demandToDrawnPoseDispatch: timestamps.sent - probe.demand,
                                workerRoundTrip: timestamps.returned - timestamps.sent,
                                upload: timestamps.uploaded - timestamps.returned,
                                uploadToDrawStart: drawStart - timestamps.uploaded,
                                sceneBeforeSubmit: submit - drawStart,
                                drawCall: elapsed - (submit - probe.start) };
                        }
                    }
                    gl.deleteQuery(query);
                };
                requestAnimationFrame(check);
            }
            """)
    await route.fulfill(response=response, body=source)


async def profile(args):
    npc_type, attack_sequence = (6593, 80) if args.lava_dragon else (2790, 5849)
    trials = ("idle", "combat") if args.lava_dragon else ("idle", "walk", "combat", "warm-idle")
    prepare = NpcWorld.prepare_updates
    world = None
    command = None
    slot = None
    first_slot = None

    spawn_x, spawn_z = (3199, 3235) if args.cross_square else (3223, 3218)

    def prepare_updates(current, views):
        nonlocal world, command
        world = current
        if command == "idle":
            npc = current.spawn(npc_type, spawn_x, spawn_z, 0, stationary=True, face_direction=1536)
            assert npc is not None and npc.index == slot
        elif command == "walk":
            current.step_npc(current.get(slot), 1, 0)
        elif command == "pair":
            for index, delay in ((first_slot, 0), (slot, 8)):
                actor = current.get(index)
                show_sequence(actor, attack_sequence, delay)
        elif command == "combat":
            show_sequence(current.get(slot), attack_sequence)
        command = None
        return prepare(current, views)

    username = "Pose" + uuid4().hex[:7]
    load_account = AccountLoader.load

    def load_at_boundary(loader, name):
        if name.lower() == username.lower():
            return {"cur_x": spawn_x - 1, "cur_z": spawn_z, "cur_level": 0}
        return load_account(loader, name)

    login = patch.object(AccountLoader, "load", load_at_boundary) if args.cross_square else nullcontext()
    texture_groups, legacy_textures = set(), set()
    raw_group = CacheScenes._cache_group

    def record_group(scenes, archive, group):
        result = raw_group(scenes, archive, group)
        if archive in (8, 9) and result:
            texture_groups.add((archive, group))
        return result

    def record_texture(request):
        match = re.search(r"/scene/npc/texture/(\d+)\.json", request.url)
        if match:
            legacy_textures.add(int(match[1]))

    with (patch.object(NpcWorld, "prepare_updates", prepare_updates), login,
          patch.object(CacheScenes, "_cache_group", record_group)):
        server = asyncio.create_task(run(args.cache, args.port, None))
        try:
            async with async_playwright() as playwright:
                browser = await playwright.chromium.launch(executable_path=args.chromium, args=[
                    "--enable-unsafe-swiftshader", "--use-angle=swiftshader", "--disable-dev-shm-usage",
                ])
                page = await browser.new_page(viewport={"width": 640, "height": 480})
                page.on("request", record_texture)
                await page.route("**/game/OsrsClientApp.js", observe)
                await page.route("**/scene.js", observe)
                if args.paired_combat:
                    await page.route("**/render/render/anim/npc.js", observe)
                await page.route("**/AsyncNpcPoseCache.js", observe)
                await page.context.route("**/NpcPoseJob.js", observe)
                url = f"http://127.0.0.1:{args.port}"
                async with asyncio.timeout(120):
                    while not server.done():
                        try:
                            await page.request.get(url, timeout=2000, fail_on_status_code=True)
                            break
                        except Exception:
                            await asyncio.sleep(0.5)
                    if server.done():
                        await server
                        raise RuntimeError("Local server exited")
                await page.goto(url)
                await page.locator("#play").click(timeout=90000)
                await page.locator("#username").fill(username)
                await page.locator("#password").fill(uuid4().hex[:12])
                await page.locator("[type=submit]").click()
                await page.wait_for_selector("#session:visible", timeout=120000)
                first_slot = slot = world._next_index
                misses = []
                for trial in trials:
                    phase = "idle" if trial == "warm-idle" else trial
                    if trial == "warm-idle":
                        slot = world._next_index
                    await page.evaluate("probe => window.poseProbe = probe",
                                        {"slot": slot, "phase": phase, "attackSequence": attack_sequence, "crossSquare": args.cross_square})
                    command = phase
                    try:
                        async with asyncio.timeout(args.draw_timeout):
                            while (ms := await page.evaluate("window.poseProbe.ms")) is None:
                                await asyncio.sleep(0.1)
                        if args.lava_dragon:
                            from api.cache.cache_store import ArchiveIndex, CacheStore, read_group_files
                            layers = await page.evaluate("window.poseProbe.textureLayers")
                            store = CacheStore(args.cache)
                            try:
                                defs = read_group_files(store, 9, ArchiveIndex.parse(store, 9), 0)
                            finally:
                                store.close()
                            required = {(8, int.from_bytes(defs[i][:2], "big")) for i, _ in layers} | {(9, 0)}
                            if not layers or not required <= texture_groups or any(i in legacy_textures for i, _ in layers):
                                raise AssertionError(f"Actor texture source mismatch: {layers}, {texture_groups}, {legacy_textures}")
                            print(f"{trial} visible texture layers {layers}, raw groups {sorted(required)}", flush=True)
                        attempts = await page.evaluate("window.poseProbe.attempts?.slice(0, 10)")
                        demands = await page.evaluate("window.poseProbe.demands")
                        if demands:
                            print(f"{trial} frame demands: {demands}", flush=True)
                        drops = await page.evaluate("window.poseProbe.capacityDrops?.slice(0, 12)")
                        if phase == "idle":
                            print(f"{trial} tile selection: {await page.evaluate('window.poseProbe.selection')}", flush=True)
                            occupants = await page.evaluate("window.poseProbe.firstQueue ?? window.poseProbe.atFirstDemand")
                            print(f"{trial} occupants at {'first drop' if drops else 'first demand'}: {occupants}", flush=True)
                        if drops:
                            print(f"{trial} full queue drops: {drops}", flush=True)
                        if attempts:
                            print(f"{trial} first owner requests: {attempts}", flush=True)
                        stages = await page.evaluate("window.poseProbe.stages")
                        detail = ", ".join(f"{key}={value:.1f}" for key, value in (stages or {}).items())
                        print(f"{trial}: {ms:.1f} ms" + (f" ({detail})" if detail else ""), flush=True)
                    except TimeoutError:
                        misses.append(trial)
                        progress = await page.evaluate("""() => {
                            const {start, demand, firstDispatch, firstUpload, draws, submissions} = window.poseProbe;
                            return {packetReceived: start !== undefined, demand: demand - start,
                                dispatch: firstDispatch - start, upload: firstUpload - start, draws, submissions};
                        }""")
                        print(f"{trial}: no visible animated draw observed {progress}", flush=True)
                    if args.cross_square:
                        owners, duplicate = await page.evaluate(
                            "() => [Object.keys(window.poseProbe.owners ?? {}), !!window.poseProbe.duplicate]")
                        expected = "49,50" if phase == "idle" else "50,50"
                        if expected not in owners or duplicate:
                            raise RuntimeError(f"{phase}: expected owner {expected}, saw {owners}, duplicate={duplicate}")
                        print(f"{trial} owner {expected}, no duplicate frame", flush=True)
                    await asyncio.sleep(1)
                if args.paired_combat:
                    await page.evaluate("""slots => {
                        window.pairProbe = {slots, exact: new Map(), draws: new Map()};
                    }""", [first_slot, slot])
                    for _ in range(4):
                        command = "pair"
                        try:
                            async with asyncio.timeout(4):
                                while not await page.evaluate("window.pairProbe.result"):
                                    await asyncio.sleep(0.1)
                            break
                        except TimeoutError:
                            continue
                    pair = await page.evaluate("window.pairProbe.result")
                    if not pair:
                        misses.append("paired combat")
                    print(f"paired combat exact visible frames: {pair}", flush=True)
                culling = await page.evaluate("window.actorBackFaceCulling")
                if culling != {"player": True, "npc": True}:
                    raise RuntimeError(f"Expected back-face culling for player and NPC draws, saw {culling}")
                print("Back-face culling active for player and NPC draws", flush=True)
                await browser.close()
                if misses:
                    raise RuntimeError("Missing visible pose for " + ", ".join(misses))
        finally:
            server.cancel()
            with suppress(asyncio.CancelledError):
                await server


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--chromium")
    parser.add_argument("--draw-timeout", type=int, default=30, help="seconds to wait for each visible draw")
    parser.add_argument("--paired-combat", action="store_true", help="check two visible cows attacking eight client cycles apart")
    parser.add_argument("--cross-square", action="store_true", help="walk the cow across the 3199/3200 boundary")
    parser.add_argument("--port", type=int, default=8091)
    parser.add_argument("--lava-dragon", action="store_true", help="check textured idle and melee draws for NPC 6593")
    args = parser.parse_args()
    if args.lava_dragon and (args.paired_combat or args.cross_square):
        parser.error("--lava-dragon uses a single stationary attacker")
    asyncio.run(profile(args))
