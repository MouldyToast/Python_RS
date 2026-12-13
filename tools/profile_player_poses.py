"""Verify the first visible local or observed player poses in a fresh Chromium login."""
import argparse
from web.cache_transport import CACHE_ID
import asyncio
import json
from contextlib import AsyncExitStack, suppress
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from playwright.async_api import async_playwright
from websockets.asyncio.client import connect

from api.combat.combat_commons.bas_anim_data import resolve_bas
from api.inv_plugin.combat_equipment_ops import equip_from_inv, unequip
from engine.game.inv import INV_INVENTORY, get_inv, inv_add
from tools.profile_npc_poses import instrument
from web import __main__ as web


async def observe(route):
    response = await route.fetch()
    source = await response.text()
    if route.request.url.endswith("/game/OsrsClientApp.js"):
        marker = "const receivedAt = performance.now();"
        source = instrument(source, marker, marker + """
            const p = window.probe;
            const pos = p?.remoteId ? message.players?.find(player => player.id === p.remoteId) : message.position;
            const previous = p?.remoteId ? visiblePlayers.find(player => player.id === p.remoteId) : currentPosition;
            if (p && pos && previous && p.start === undefined) {
                p.lastPosition = [pos.x, pos.z];
                const distance = Math.max(Math.abs(pos.x - previous.x), Math.abs(pos.z - previous.z));
                const weapon = value => value.equipment?.split(",")[3];
                if ((p.phase === 'equip' && weapon(pos) === '4151' && weapon(previous) !== '4151') ||
                    (p.phase === 'unequip' && weapon(previous) === '4151' && weapon(pos) !== '4151') ||
                    (p.phase === 'walk' && distance === 1) || (p.phase === 'run' && distance === 2) ||
                    (['attack', 'block', 'skilling'].includes(p.phase) && pos.action?.seqId === p.seq)) p.start = receivedAt;
            }
        """)
        marker = "function positionKey("
        source = instrument(source, marker, """
            window.probeWalk = (dx, ctrl) => connection.send(JSON.stringify({
                type: "walk", x: currentPosition.x + dx, z: currentPosition.z, ctrl
            }));
        """ + marker)
    elif route.request.url.endswith("/PlayerRenderer.js"):
        marker = "const group = drawGroup(base, unanimated ? undefined : sample);"
        source = instrument(source, marker, """
            const p = window.probe;
            let stage;
            if (p?.start !== undefined && player === p.target && sample) {
                p.firstSample ??= performance.now();
                p.firstSeq ??= sample.seqId;
                p.lastSequence = sample.seqId;
                const moving = p.phase === "walk" || p.phase === "run";
                const traversal = p.phase === "run" ? 2 : 1;
                if (p.sequences.includes(sample.seqId) && (!moving ||
                    (player.path.stepSpeed > 0 && player.path.target.traversal === traversal))) {
                    const skeletal = sample.skeletalId !== undefined;
                    const groupId = (skeletal ? sample.skeletalId : sample.frameId) >>> 16;
                    stage = p.stages[sample.seqId] ??= {selected: performance.now(), seq: sample.seqId,
                        firstGroup: `/scene/cache/__CACHE_ID__/${skeletal ? 22 : 0}/${groupId}.dat2`};
                }
            }
            """.replace("__CACHE_ID__", str(CACHE_ID)) + marker + """
            if (stage && group && (!["equip", "unequip"].includes(p.phase) || group.base.appearance === getCacheKey(player))) {
                stage.ready ??= performance.now();
                p.group = {key: group.key, stage};
            }
        """)
        marker = "for (const player of group.players) result.set(player, model);"
        source = instrument(source, marker, marker + """
            const p = window.probe;
            if (p?.group?.key === group.key && group.players.includes(p.target) &&
                (model.poseRow !== undefined || model.bytes > 0)) p.draw = {model, stage: p.group.stage};
        """)
        source = instrument(source, "const groups = new Map();", """
            if (window.probe) window.probe.group = window.probe.draw = undefined;
            const groups = new Map();
        """)
    else:
        marker = "const playerModels = playerRenderer.preparePoses"
        source = instrument(source, marker, "if (window.probe) window.probe.target = window.probe.remoteId ? players.get(window.probe.remoteId) : local; " + marker)
        marker = "gl.drawArrays(gl.TRIANGLES, start / 9, (end - start) / 9);"
        source = instrument(source, marker, """
            const p = window.probe;
            const model = actor === p?.target && p.draw?.model;
            const query = model && !p.result && model.buffer === buffer && (model.poseRow ?? -1) === poseRow
                && !document.querySelector("#session").hidden && gl.createQuery();
            if (query) gl.beginQuery(gl.ANY_SAMPLES_PASSED, query);
            """ + marker + """
            if (query) {
                gl.endQuery(gl.ANY_SAMPLES_PASSED);
                const elapsed = performance.now() - p.start;
                const {selected, ready, seq} = p.draw.stage;
                const poll = () => {
                    if (!gl.getQueryParameter(query, gl.QUERY_RESULT_AVAILABLE)) return requestAnimationFrame(poll);
                    if (gl.getQueryParameter(query, gl.QUERY_RESULT) && elapsed < (p.result?.ms ?? Infinity))
                        p.result = {ms: elapsed, poseRow, seq, firstSeq: p.firstSeq, toFirstSample: p.firstSample - p.start,
                            firstSampleToSelection: selected - p.firstSample,
                            selectionToReady: ready - selected, readyToDraw: elapsed - (ready - p.start)};
                    gl.deleteQuery(query);
                };
                requestAnimationFrame(poll);
            }
        """)
    await route.fulfill(response=response, body=source)


async def login_actor(stack, url, username):
    socket = await stack.enter_async_context(connect(url.replace("http:", "ws:") + "/game", origin=url))
    await socket.send(json.dumps({"type": "login", "username": username, "password": uuid4().hex[:12]}))
    async with asyncio.timeout(30):
        async for raw in socket:
            message = json.loads(raw)
            if message["type"] == "login_error":
                raise RuntimeError(message["message"])
            if message["type"] == "tick":
                break
        else:
            raise RuntimeError("Actor disconnected during login")

    async def drain():
        async for _ in socket:
            pass

    reader = asyncio.create_task(drain())

    async def stop_reader():
        reader.cancel()
        with suppress(asyncio.CancelledError):
            await reader

    stack.push_async_callback(stop_reader)
    return socket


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
                page = await browser.new_page(viewport={"width": 640, "height": 480}, reduced_motion=args.motion)
                for module in ("game/OsrsClientApp", "scene", "PlayerRenderer"):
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
                await page.add_init_script("performance.setResourceTimingBufferSize(8192)")
                await page.goto(url)
                await page.locator("#play").click(timeout=90000)
                username = "Pose" + uuid4().hex[:7]
                await page.locator("#username").fill(username)
                await page.locator("#password").fill(uuid4().hex[:12])
                await page.locator("[type=submit]").click()
                await page.wait_for_selector("#session:visible", timeout=120000)
                actor_socket = None
                if args.observer:
                    username = "Actor" + uuid4().hex[:7]
                    actor_socket = await login_actor(stack, url, username)
                session = next(s for s in game._players.values() if s.username.lower() == username.lower())
                if actor_socket:
                    # Look down on the two accounts so the observer cannot hide the actor.
                    await page.locator("#map").hover()
                    position = await page.locator("#map").bounding_box()
                    await page.mouse.down(button="middle")
                    await page.mouse.move(position["x"] + position["width"] / 2,
                                          position["y"] + position["height"] / 2 + 85)
                    await page.mouse.up(button="middle")
                    await actor_socket.send(json.dumps({"type": "walk", "x": session.cur_x + 3, "z": session.cur_z}))
                    await asyncio.sleep(2)
                anim = session.player_info_state.render_animations()
                for phase, seq in (("idle", anim[0]), ("walk", anim[2]), ("run", anim[6]), ("attack", 422),
                                   ("block", 424), ("skilling", 621), ("equip", resolve_bas(4151)[0]),
                                   ("unequip", anim[0])):
                    await page.evaluate("""([phase, seq, sequences, remoteId]) => {
                        window.probe = {phase, seq, sequences, remoteId, stages: {}};
                        if (phase === 'idle') window.probe.start = performance.now();
                    }""", [phase, seq, anim[2:6] if phase == "walk" else [seq],
                           session.player_index if actor_socket else None])
                    if phase in ("walk", "run"):
                        session.running = phase == "run"
                        dx = 3 if phase == "walk" else (-4 if actor_socket else 8)
                        if actor_socket:
                            await actor_socket.send(json.dumps({"type": "walk", "x": session.cur_x + dx, "z": session.cur_z}))
                        else:
                            await page.evaluate("dx => probeWalk(dx, false)", dx)
                    elif phase in ("attack", "block", "skilling"):
                        session.player_info_state.set_sequence(seq)
                    elif phase == "equip":
                        inventory = get_inv(session, INV_INVENTORY)
                        if inv_add(inventory, game, 4151, 1) != 1:
                            raise RuntimeError("Could not add the test weapon")
                        slot = next(i for i, item in enumerate(inventory) if item and item[0] == 4151)
                        equip_from_inv(game.combat_system.equip_ctx, session, slot)
                    elif phase == "unequip":
                        unequip(game.combat_system.equip_ctx, session, 3)
                    try:
                        async with asyncio.timeout(25):
                            while not (result := await page.evaluate("window.probe.result")):
                                await asyncio.sleep(0.1)
                    except TimeoutError:
                        state = await page.evaluate("""() => {
                            const {phase, start, lastPosition, lastSequence, stages, remoteId} = probe;
                            return {phase, start, lastPosition, lastSequence, stages, remoteId};
                        }""")
                        raise RuntimeError(f"No visible player pose: {state}") from None
                    groups = await page.evaluate("""() => Object.values(probe.stages).map(stage => {
                        const url = new URL(stage.firstGroup, location.href).href;
                        const entry = performance.getEntriesByName(url, "resource").at(-1);
                        return {seq: stage.seq, group: stage.firstGroup, selected: stage.selected - probe.start,
                            fetchStart: entry && entry.startTime - probe.start,
                            responseEnd: entry && entry.responseEnd - probe.start,
                            ready: stage.ready === undefined ? null : stage.ready - probe.start};
                    })""")
                    print(phase, result, groups, flush=True)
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
    parser.add_argument("--observer", action="store_true", help="Observe a second native-backed login from Chromium")
    parser.add_argument("--port", type=int, default=8092)
    asyncio.run(profile(parser.parse_args()))
