"""Run from the repository root: python -m tools.profile_npc_poses --cache PATH.

Uses an isolated local game server, a fresh browser profile and a test player.
Install Playwright for Python and Chromium, or pass --chromium PATH.
"""
import argparse
import asyncio
from contextlib import nullcontext, suppress
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from playwright.async_api import async_playwright

from api.account.loader.account_loader import AccountLoader
from engine.game.npc_world import NpcWorld
from web.__main__ import run


def instrument(source, before, replacement):
    if source.count(before) != 1:
        raise ValueError(f"Expected one renderer instrumentation point for {before!r}")
    return source.replace(before, replacement)


async def observe(route):
    response = await route.fetch()
    source = await response.text()
    if route.request.url.endswith("/app.js"):
        token = "actors.set(npc.id,"
        source = instrument(source, token, """
            const probe = window.poseProbe;
            if (probe && npc.id === probe.slot && probe.start === undefined &&
                (probe.phase === "idle" ||
                 (probe.phase === "walk" && npc.stepId !== visibleNpcs.get(npc.id)?.stepId) ||
                 (probe.phase === "combat" && npc.action?.seqId === 5849))) {
                probe.start = receivedAt;
                probe.type = npc.type;
                probe.decoded = performance.now();
            }
            """ + token)
    elif route.request.url.endswith("/AsyncNpcPoseCache.js"):
        token = 'const geometries = await worker.loadNpcPose('
        source = instrument(source, token, """
            const probe = window.poseProbe;
            const tracing = probe?.phase === name && probe.track === track && probe.start !== undefined;
            const sent = performance.now();
            if (tracing) probe.firstDispatch ??= sent;
            """ + token)
        token = "const buffer = uploadPose(geometry);"
        source = instrument(source, token, "const returned = performance.now(); " + token + """
            if (tracing) {
                probe.firstUpload ??= performance.now();
                probe.buffers.set(buffer, { sent, returned, uploaded: performance.now() });
            }
            """)
    else:
        for token, stage in (
            ("void loadNpc(type, entry);", "bindRequested"),
            ("if (model?.skipped) return;", "bindReturned"),
            ("uploadActor(entry.buffer, geometry);", "bindUpload"),
        ):
            source = instrument(source, token, f"""
                if (window.poseProbe?.type === type && window.poseProbe.start !== undefined)
                    window.poseProbe.{stage} ??= performance.now();
                """ + token)
        token = "const ordered = [...nearest].sort"
        source = instrument(source, token, """
            const bindProbe = window.poseProbe;
            if (bindProbe?.phase === "idle" && nearest.has(bindProbe.type)) {
                bindProbe.bindEligible ??= performance.now();
                bindProbe.initialBindSlots ??= available;
            }
            """ + token)
        token = "const center = (mesh.size - 1) / 2;"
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
                timing.beforeBindUpload ??= !npcMesh.buffer;
                timing.demand ??= performance.now();
            }
            """ + token)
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
        token = "function drawGroundedPose(layout, start = 0, end = count)"
        source = instrument(source, token, "let measuredPhase, measuredBuffer; " + token)
        token = "drawPose(layouts.get(action.buffer), action.buffer);"
        source = instrument(source, token, 'if (action.bytes) measuredPhase = "combat"; ' + token)
        token = "drawPose(layouts.get(pose), pose);"
        source = instrument(source, token, """
            if (current || ready || (pose !== buffer && previous?.track === animation)) { measuredPhase = name; measuredBuffer = pose; }
            """ + token)
        token = "gl.drawArrays(gl.TRIANGLES, start / 9, (end - start) / 9);"
        source = instrument(source, token, """
            const probe = window.poseProbe;
            const measure = probe && actor.id === probe.slot && measuredPhase === probe.phase &&
                probe.start !== undefined && probe.ms === undefined && !document.querySelector("#session").hidden;
            const drawStart = probe?.drawStart;
            if (measure) probe.submissions = (probe.submissions ?? 0) + 1;
            const query = measure && gl.createQuery();
            if (query) gl.beginQuery(gl.ANY_SAMPLES_PASSED, query);
            const submit = query && performance.now();
            """ + token + """
            if (query) {
                gl.endQuery(gl.ANY_SAMPLES_PASSED);
                const elapsed = performance.now() - probe.start;
                const check = () => {
                    if (!gl.getQueryParameter(query, gl.QUERY_RESULT_AVAILABLE)) return requestAnimationFrame(check);
                    if (gl.getQueryParameter(query, gl.QUERY_RESULT) && elapsed < (probe.ms ?? Infinity)) {
                        probe.ms = elapsed;
                        const timestamps = probe.buffers?.get(measuredBuffer);
                        if (probe.demand !== undefined) {
                            probe.stages = { packetToDemand: probe.demand - probe.start,
                                demandBeforeBindUpload: Number(probe.beforeBindUpload) };
                        }
                        if (timestamps) {
                            probe.stages = { ...probe.stages,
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
    prepare = NpcWorld.prepare_updates
    world = None
    command = None
    slot = None

    spawn_x, spawn_z = (3199, 3235) if args.cross_square else (3223, 3218)

    def prepare_updates(current):
        nonlocal world, command
        world = current
        if command == "idle":
            assert current._next_index == slot
            current._spawn(2790, spawn_x, spawn_z, 0, stationary=True, face_direction=1536)
        elif command == "walk":
            current.step_npc(current.get(slot), 1, 0)
        elif command == "combat":
            current.get(slot).anim_id = 5849
        command = None
        return prepare(current)

    username = "Pose" + uuid4().hex[:7]
    load_account = AccountLoader.load

    def load_at_boundary(loader, name):
        if name.lower() == username.lower():
            return {"cur_x": spawn_x - 1, "cur_z": spawn_z, "cur_level": 0}
        return load_account(loader, name)

    login = patch.object(AccountLoader, "load", load_at_boundary) if args.cross_square else nullcontext()
    with patch.object(NpcWorld, "prepare_updates", prepare_updates), login:
        server = asyncio.create_task(run(args.cache, args.port, None))
        try:
            async with async_playwright() as playwright:
                browser = await playwright.chromium.launch(executable_path=args.chromium, args=[
                    "--enable-unsafe-swiftshader", "--use-angle=swiftshader", "--disable-dev-shm-usage",
                ])
                page = await browser.new_page(viewport={"width": 640, "height": 480})
                await page.route("**/app.js", observe)
                await page.route("**/scene.js", observe)
                await page.route("**/AsyncNpcPoseCache.js", observe)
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
                slot = world._next_index
                misses = []
                for trial in ("idle", "walk", "combat", "warm-idle"):
                    phase = "idle" if trial == "warm-idle" else trial
                    if trial == "warm-idle":
                        slot = world._next_index
                    await page.evaluate("probe => window.poseProbe = probe",
                                        {"slot": slot, "phase": phase, "crossSquare": args.cross_square})
                    command = phase
                    try:
                        async with asyncio.timeout(30):
                            while (ms := await page.evaluate("window.poseProbe.ms")) is None:
                                await asyncio.sleep(0.1)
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
    parser.add_argument("--cross-square", action="store_true", help="walk the cow across the 3199/3200 boundary")
    parser.add_argument("--port", type=int, default=8091)
    asyncio.run(profile(parser.parse_args()))
