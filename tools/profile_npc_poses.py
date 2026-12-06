"""Run from the repository root: python -m tools.profile_npc_poses --cache PATH.

Uses an isolated local game server, a fresh browser profile and a test player.
Install Playwright for Python and Chromium, or pass --chromium PATH.
"""
import argparse
import asyncio
from contextlib import suppress
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from playwright.async_api import async_playwright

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
            }
            """ + token)
    elif route.request.url.endswith("/AsyncNpcPoseCache.js"):
        token = 'const geometries = await worker.request("npc-poses",'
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
        token = "npcPoses.queue(actor, npcMesh, name, animation, movementTime, now);"
        source = instrument(source, token, """
            const timing = window.poseProbe;
            if (timing?.slot === actor.id && timing.phase === name && timing.start !== undefined) {
                timing.track = animation;
                timing.buffers ??= new WeakMap();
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
        token = "function drawGroundedPose(layout)"
        source = instrument(source, token, "let measuredPhase, measuredBuffer; " + token)
        token = "drawPose(layouts.get(action.buffer), action.buffer);"
        source = instrument(source, token, 'if (action.bytes) measuredPhase = "combat"; ' + token)
        token = "drawPose(layouts.get(pose), pose);"
        source = instrument(source, token, """
            if (current || ready || (pose !== buffer && previous?.track === animation)) { measuredPhase = name; measuredBuffer = pose; }
            """ + token)
        token = "gl.drawArrays(gl.TRIANGLES, 0, count / 9);"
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
                        if (timestamps) {
                            probe.stages = { packetToDemand: probe.demand - probe.start,
                                demandToDispatch: timestamps.sent - probe.demand,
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

    def prepare_updates(current):
        nonlocal world, command
        world = current
        if command == "idle":
            assert current._next_index == slot
            current._spawn(2790, 3223, 3218, 0, stationary=True, face_direction=1536)
        elif command == "walk":
            current.step_npc(current.get(slot), 1, 0)
        elif command == "combat":
            current.get(slot).anim_id = 5849
        command = None
        return prepare(current)

    with patch.object(NpcWorld, "prepare_updates", prepare_updates):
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
                await page.locator("#username").fill("Pose" + uuid4().hex[:7])
                await page.locator("#password").fill(uuid4().hex[:12])
                await page.locator("[type=submit]").click()
                await page.wait_for_selector("#session:visible", timeout=120000)
                slot = world._next_index
                misses = []
                for phase in ("idle", "walk", "combat"):
                    await page.evaluate("probe => window.poseProbe = probe", {"slot": slot, "phase": phase})
                    command = phase
                    try:
                        async with asyncio.timeout(30):
                            while (ms := await page.evaluate("window.poseProbe.ms")) is None:
                                await asyncio.sleep(0.1)
                        stages = await page.evaluate("window.poseProbe.stages")
                        detail = ", ".join(f"{key}={value:.1f}" for key, value in (stages or {}).items())
                        print(f"{phase}: {ms:.1f} ms" + (f" ({detail})" if detail else ""), flush=True)
                    except TimeoutError:
                        misses.append(phase)
                        progress = await page.evaluate("""() => {
                            const {start, demand, firstDispatch, firstUpload, draws, submissions} = window.poseProbe;
                            return {packetReceived: start !== undefined, demand: demand - start,
                                dispatch: firstDispatch - start, upload: firstUpload - start, draws, submissions};
                        }""")
                        print(f"{phase}: no visible animated draw observed {progress}", flush=True)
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
    parser.add_argument("--port", type=int, default=8091)
    asyncio.run(profile(parser.parse_args()))
