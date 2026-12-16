"""Measure NPC visibility on cold login, entry into another square and a same-session revisit."""
import argparse
import asyncio
import json
from contextlib import suppress
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from playwright.async_api import async_playwright

from engine.game.entity.util.pathing_entity_common import telejump
from tools.profile_npc_poses import instrument
from web import __main__ as web


async def observe(route):
    response = await route.fetch()
    source = await response.text()
    if route.request.url.endswith("/game/OsrsClientApp.js"):
        marker = "currentPosition = next;"
        source = instrument(source, marker, """
            const p = window.squareProbe;
            if (p && next.x === p.x && next.z === p.z) p.start ??= performance.now();
        """ + marker)
        marker = "session.hidden = false;"
        source = instrument(source, marker, marker + """
            if (window.squareProbe?.start !== undefined) window.squareProbe.shown = performance.now();
        """)
    elif route.request.url.endswith("/game/MapManager.js"):
        marker = "this.initialWindow.resolve(this.isSceneReady());"
        source = instrument(source, marker, marker + """
            const p = window.squareProbe;
            if (p?.start !== undefined) p.foregroundReady = performance.now();
        """)
    else:
        marker = "mapManager.setMesh(key, square);"
        source = instrument(source, marker, marker + """
            const p = window.squareProbe;
            if (p?.start !== undefined && document.querySelector("#session").hidden)
                (p.squares ??= []).push([key, Math.round(performance.now() - p.start)]);
            if (p?.start !== undefined && key === p.key) p.installed ??= performance.now();
        """)
        marker = "if (!terrain.has(key)) continue;\n            for (const { template: mesh"
        source = instrument(source, marker, """
            const p = window.squareProbe;
            if (p?.start !== undefined && p.key === key && terrain.has(key)) p.ready ??= performance.now();
        """ + marker)
        marker = "gl.drawArrays(gl.TRIANGLES, start / 9, (end - start) / 9);"
        source = instrument(source, marker, """
            const p = window.squareProbe;
            const kind = layout === layouts.get(npcMesh?.buffer) ? "static" : "animated";
            const query = p?.start !== undefined && actor.id === p.slot && npcMesh &&
                !document.querySelector("#session").hidden && p[kind] === undefined && gl.createQuery();
            const submitted = query && performance.now();
            if (query) gl.beginQuery(gl.ANY_SAMPLES_PASSED, query);
        """ + marker + """
            if (query) {
                gl.endQuery(gl.ANY_SAMPLES_PASSED);
                const poll = () => {
                    if (!gl.getQueryParameter(query, gl.QUERY_RESULT_AVAILABLE)) return requestAnimationFrame(poll);
                    if (gl.getQueryParameter(query, gl.QUERY_RESULT))
                        p[kind] = Math.min(submitted, p[kind] ?? Infinity);
                    gl.deleteQuery(query);
                };
                requestAnimationFrame(poll);
            }
        """)
    await route.fulfill(response=response, body=source)


async def profile(args):
    locations = [(3222, 3218), (3212, 3424)]
    start = web.start_server
    slots = []
    game = None

    async def capture(*values):
        nonlocal game
        server = await start(*values)
        game = server.game
        world = game.npc_world
        for x, z in locations:
            slots.append(world._next_index)
            if not world._spawn(2790, x + 1, z, 0, stationary=True):
                raise RuntimeError("Could not spawn the scene-entry probe NPC")
        return server

    with patch.object(web, "start_server", capture):
        task = asyncio.create_task(web.run(args.cache, args.port, None))
        try:
            async with async_playwright() as playwright:
                browser = await playwright.chromium.launch(executable_path=args.chromium, args=[
                    "--enable-unsafe-swiftshader", "--use-angle=swiftshader", "--disable-dev-shm-usage"])
                page = await browser.new_page(viewport={"width": 640, "height": 480})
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
                for module in ("app", "scene", "game/MapManager"):
                    await page.route(f"**/{module}.js", observe)
                await page.goto(url)
                await page.locator("#play").click(timeout=90000)
                username = "Entry" + uuid4().hex[:7]
                await page.locator("#username").fill(username)
                await page.locator("#password").fill(uuid4().hex[:12])
                for phase, index in [("login", 0), ("entry", 1), ("revisit", 0)]:
                    x, z = locations[index]
                    await page.evaluate("p => window.squareProbe = p", {
                        "slot": slots[index], "x": x, "z": z, "key": f"{x >> 6},{z >> 6}"})
                    if phase == "login":
                        await page.locator("[type=submit]").click()
                    else:
                        session = next(s for s in game._players.values() if s.username.lower() == username.lower())
                        telejump(session, x, z, 0)
                    try:
                        async with asyncio.timeout(120):
                            while not await page.evaluate("Number.isFinite(window.squareProbe.animated)"):
                                await asyncio.sleep(0.1)
                    finally:
                        record = await page.evaluate("window.squareProbe")
                        stages = {k: round(record[k] - record["start"]) if k in record else None
                                  for k in ("installed", "ready", "foregroundReady", "shown", "static", "animated")}
                        stages["squares"] = record.get("squares", [])
                        print(phase, json.dumps(stages), flush=True)
                await browser.close()
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--chromium")
    parser.add_argument("--port", type=int, default=8091)
    asyncio.run(profile(parser.parse_args()))
