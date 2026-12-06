"""Check local and observed player draw positions at a cache 2777 corner."""
import argparse
import asyncio
import json
from contextlib import AsyncExitStack, suppress
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from playwright.async_api import async_playwright
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from tools.profile_npc_poses import instrument
from tools.profile_player_poses import login_actor
from web import __main__ as web

START = (3223, 3218)
CORNER = (3224, 3218)
END = (3224, 3217)


async def observe(route):
    response = await route.fetch()
    source = await response.text()
    if route.request.url.endswith("/app.js"):
        marker = "const receivedAt = performance.now();"
        source = instrument(source, marker, marker + """
            const probe = window.movementProbe;
            const position = probe?.remoteId
                ? message.players?.find(player => player.id === probe.remoteId) : message.position;
            if (probe && position) probe.confirmed.push([position.x, position.z, position.traversal]);
        """)
        marker = "function positionKey("
        source = instrument(source, marker, """
            window.probeWalk = ({x, z}) => connection.send(JSON.stringify({type: "walk", x, z}));
        """ + marker)
    elif route.request.url.endswith("/PlayerEcs.js"):
        marker = "const cycle = Math.floor(now / CLIENT_CYCLE_MS);\n    while (path.cycle < cycle"
        source = instrument(source, marker, """
    // Sample each client cycle even when the hosted GPU skips display frames.
    let cycle = Math.floor(now / CLIENT_CYCLE_MS);
    const probe = window.movementProbe;
    if (probe) {
        const newFrame = probe.frame === now && path.lastProbeSample !== now;
        cycle = Math.min(cycle, path.cycle + (newFrame ? 1 : 0));
        if (newFrame) path.lastProbeSample = now;
    }
    while (path.cycle < cycle""")
    else:
        marker = "function draw(now) {"
        source = instrument(source, marker, marker + """
        if (window.movementProbe) window.movementProbe.frame = now;
        """)
        marker = "gl.drawArrays(gl.TRIANGLES, start / 9, (end - start) / 9);"
        source = instrument(source, marker, """
                const probe = window.movementProbe;
                const expected = probe?.remoteId ? players.get(probe.remoteId) : local;
                let query, sample, leg;
                if (probe && actor === expected && !alphaOnly) {
                    const x = offset[0] + baseX + 31.5, z = offset[2] + baseZ + 31.5;
                    sample = [x, z, actor.gait];
                    probe.submitted.push(sample);
                    const [startX, startZ] = probe.start;
                    const [endX, endZ] = probe.end;
                    if (x === startX && z === startZ) leg = "start";
                    else if (x === endX && z === endZ) leg = "end";
                    else if (z === startZ && x > startX && x < endX) leg = "east";
                    else if (x === endX && z < startZ && z > endZ) leg = "south";
                    if (leg && !probe.results[leg]) {
                        query = gl.createQuery();
                        probe.results[leg] = "pending";
                    }
                }
                if (query) gl.beginQuery(gl.ANY_SAMPLES_PASSED, query);
                """ + marker + """
                if (query) {
                    gl.endQuery(gl.ANY_SAMPLES_PASSED);
                    const poll = () => {
                        if (!gl.getQueryParameter(query, gl.QUERY_RESULT_AVAILABLE)) return requestAnimationFrame(poll);
                        probe.results[leg] = Boolean(gl.getQueryParameter(query, gl.QUERY_RESULT));
                        gl.deleteQuery(query);
                    };
                    requestAnimationFrame(poll);
                }
        """)
    await route.fulfill(response=response, body=source)


async def wait_for_draw(page, checkpoints, actor):
    try:
        await page.wait_for_function("""checkpoints => checkpoints.every(key => movementProbe.results[key] === true)""",
                                     arg=checkpoints, timeout=45_000)
    except PlaywrightTimeoutError:
        details = await page.evaluate("""() => {
            const {results, confirmed, submitted} = movementProbe;
            return {results, confirmed: confirmed.slice(-12), submitted: submitted.slice(-12)};
        }""")
        raise AssertionError(f"Expected draws at {checkpoints}, server tile {(actor.cur_x, actor.cur_z)}: {details}") from None


async def verify_corner(page, actor, walk, remote_id=None, running=True):
    await page.evaluate("""([remoteId, start, end]) => {
        window.movementProbe = {remoteId, start, end, confirmed: [], submitted: [], results: {}};
    }""", [remote_id, START, END])
    await walk(*START)
    await wait_for_draw(page, ["start"], actor)
    await page.evaluate("movementProbe = {...movementProbe, confirmed: [], submitted: [], results: {}}")
    actor.running = running
    await walk(*END)
    await wait_for_draw(page, ["east", "south", "end"], actor)
    probe = await page.evaluate("movementProbe")
    drawn = probe["submitted"]
    confirmed = probe["confirmed"]
    expected = [[*END, 2]] if running else [[*CORNER, 1], [*END, 1]]
    assert [p for p in confirmed if p[2] in (1, 2)] == expected, confirmed
    assert all(tuple(p[:2]) in (START, END) or (not running and tuple(p[:2]) == CORNER)
               for p in confirmed), confirmed
    assert all(z == START[1] or x == END[0] for x, z, _ in drawn), drawn
    print({"observer": remote_id is not None, "confirmed_movement": expected,
           "submitted_draws": len(drawn), "visible_checkpoints": probe["results"],
           "legs": [START, CORNER, END]}, flush=True)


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
            async with async_playwright() as playwright, AsyncExitStack() as stack:
                browser = await playwright.chromium.launch(executable_path=args.chromium, args=[
                    "--enable-unsafe-swiftshader", "--use-angle=swiftshader", "--disable-dev-shm-usage"])
                stack.push_async_callback(browser.close)
                page = await browser.new_page(viewport={"width": 640, "height": 480})
                for module in ("app", "scene", "PlayerEcs"):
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
                assert not game.map_loader.can_travel(0, *START, 1, -1)
                assert game.map_loader.find_path(0, *START, *END) == [CORNER, END]
                await page.goto(url)
                await page.locator("#play").click(timeout=90_000)
                username = "Corner" + uuid4().hex[:7]
                await page.locator("#username").fill(username)
                await page.locator("#password").fill(uuid4().hex[:12])
                await page.locator("[type=submit]").click()
                await page.wait_for_selector("#session:visible", timeout=120_000)
                await page.locator("#map").hover()
                canvas = await page.locator("#map").bounding_box()
                await page.mouse.down(button="middle")
                await page.mouse.move(canvas["x"] + canvas["width"] / 2, canvas["y"] + canvas["height"] / 2 + 85)
                await page.mouse.up(button="middle")
                local = next(s for s in game._players.values() if s.username.casefold() == username.casefold())

                async def walk(x, z):
                    await page.evaluate("probeWalk", {"x": x, "z": z})

                await verify_corner(page, local, walk)
                await verify_corner(page, local, walk, running=False)
                await walk(3225, 3218)
                await page.locator("#position").get_by_text("3225, 3218 · Plane 0").wait_for()
                # Keep the observed player separate from the camera-followed avatar.
                username = "Corner" + uuid4().hex[:7]
                socket = await login_actor(stack, url, username)
                remote = next(s for s in game._players.values() if s.username.casefold() == username.casefold())

                async def remote_walk(x, z):
                    await socket.send(json.dumps({"type": "walk", "x": x, "z": z}))

                await verify_corner(page, remote, remote_walk, remote.player_index)
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--chromium")
    parser.add_argument("--port", type=int, default=8095)
    asyncio.run(profile(parser.parse_args()))
