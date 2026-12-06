"""Verify the first visible local player poses in a fresh Chromium login."""
import argparse
import asyncio
from contextlib import suppress
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from playwright.async_api import async_playwright

from tools.profile_npc_poses import instrument
from web import __main__ as web


async def observe(route):
    response = await route.fetch()
    source = await response.text()
    if route.request.url.endswith("/app.js"):
        marker = "const receivedAt = performance.now();"
        source = instrument(source, marker, marker + """
            const p = window.probe, pos = message.position;
            if (p && pos && p.start === undefined) {
                p.lastPosition = [pos.x, pos.z];
                const distance = Math.max(Math.abs(pos.x - currentPosition.x), Math.abs(pos.z - currentPosition.z));
                if ((p.phase === 'walk' && distance === 1) || (p.phase === 'run' && distance === 2) ||
                    (p.phase === 'action' && pos.action?.seqId === p.seq)) p.start = receivedAt;
            }
        """)
        marker = "function positionKey("
        source = instrument(source, marker, """
            window.probeWalk = (dx, ctrl) => connection.send(JSON.stringify({
                type: "walk", x: currentPosition.x + dx, z: currentPosition.z, ctrl
            }));
        """ + marker)
    elif route.request.url.endswith("/PlayerRenderer.js"):
        marker = "const group = drawGroup(base, sample);"
        source = instrument(source, marker, marker + """
            const p = window.probe;
            if (p?.start !== undefined && sample) p.lastSequence = sample.seqId;
            if (p?.start !== undefined && sample?.seqId === p.seq && group)
                (p.groups ??= new Map()).set(player, group.key);
        """)
        marker = "for (const player of group.players) result.set(player, model);"
        source = instrument(source, marker, marker + """
            const p = window.probe;
            if (p && (model.poseRow !== undefined || model.bytes > 0))
                for (const player of group.players) if (p.groups?.get(player) === group.key)
                    (p.draws ??= new Map()).set(player, model);
        """)
        source = instrument(source, "const groups = new Map();", """
            window.probe?.groups?.clear();
            window.probe?.draws?.clear();
            const groups = new Map();
        """)
    else:
        marker = "gl.drawArrays(gl.TRIANGLES, 0, count / 9);"
        source = instrument(source, marker, """
            const p = window.probe;
            const model = actor === local && p?.draws?.get(actor);
            const query = model && !p.result && model.buffer === buffer && (model.poseRow ?? -1) === poseRow
                && !document.querySelector("#session").hidden && gl.createQuery();
            if (query) gl.beginQuery(gl.ANY_SAMPLES_PASSED, query);
            """ + marker + """
            if (query) {
                gl.endQuery(gl.ANY_SAMPLES_PASSED);
                const elapsed = performance.now() - p.start;
                const poll = () => {
                    if (!gl.getQueryParameter(query, gl.QUERY_RESULT_AVAILABLE)) return requestAnimationFrame(poll);
                    if (gl.getQueryParameter(query, gl.QUERY_RESULT) && elapsed < (p.result?.ms ?? Infinity))
                        p.result = {ms: elapsed, poseRow};
                    gl.deleteQuery(query);
                };
                requestAnimationFrame(poll);
            }
        """)
    await route.fulfill(response=response, body=source)


async def profile(args):
    start_server = web.start_server
    game = None

    async def capture(*values):
        nonlocal game
        server = await start_server(*values)
        game = server.game
        return server

    with patch.object(web, "start_server", capture):
        task = asyncio.create_task(web.run(args.cache, args.port, None))
        try:
            async with async_playwright() as playwright:
                browser = await playwright.chromium.launch(executable_path=args.chromium, args=[
                    "--enable-unsafe-swiftshader", "--use-angle=swiftshader", "--disable-dev-shm-usage"])
                page = await browser.new_page(viewport={"width": 640, "height": 480}, reduced_motion=args.motion)
                for module in ("app", "scene", "PlayerRenderer"):
                    await page.route(f"**/{module}.js", observe)
                url = f"http://127.0.0.1:{args.port}"
                async with asyncio.timeout(120):
                    while True:
                        if task.done():
                            await task
                            raise RuntimeError("Game server exited")
                        try:
                            await page.request.get(url, fail_on_status_code=True, timeout=2000)
                            break
                        except Exception:
                            await asyncio.sleep(0.3)
                await page.goto(url)
                await page.locator("#play").click(timeout=90000)
                username = "Pose" + uuid4().hex[:7]
                await page.locator("#username").fill(username)
                await page.locator("#password").fill(uuid4().hex[:12])
                await page.locator("[type=submit]").click()
                await page.wait_for_selector("#session:visible", timeout=120000)
                session = next(s for s in game._players.values() if s.username.lower() == username.lower())
                anim = session.player_info_state.render_animations()
                for phase, seq in (("idle", anim[0]), ("walk", anim[2]), ("run", anim[6]), ("action", 422)):
                    await page.evaluate("""([phase, seq]) => {
                        window.probe = {phase, seq};
                        if (phase === 'idle') window.probe.start = performance.now();
                    }""", [phase, seq])
                    if phase in ("walk", "run"):
                        session.running = phase == "run"
                        await page.evaluate("dx => probeWalk(dx, false)", 3 if phase == "walk" else 8)
                    elif phase == "action":
                        session.player_info_state.set_sequence(seq)
                    try:
                        async with asyncio.timeout(25):
                            while not (result := await page.evaluate("window.probe.result")):
                                await asyncio.sleep(0.1)
                    except TimeoutError:
                        state = await page.evaluate("JSON.parse(JSON.stringify(window.probe))")
                        raise RuntimeError(f"No visible player pose: {state}") from None
                    print(phase, seq, result, flush=True)
                    await asyncio.sleep(2)
                await browser.close()
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--chromium")
    parser.add_argument("--motion", choices=("reduce", "no-preference"), default="reduce")
    parser.add_argument("--port", type=int, default=8092)
    asyncio.run(profile(parser.parse_args()))
