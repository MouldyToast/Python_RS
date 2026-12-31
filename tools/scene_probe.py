"""Collect Stage 0B browser evidence with the installed Edge and local cache."""

import argparse
import asyncio
from collections import deque
from contextlib import asynccontextmanager, contextmanager, redirect_stdout
from datetime import datetime
import gc
import json
import logging
import os
from pathlib import Path
import platform
import sys
from tempfile import TemporaryDirectory
import time
from unittest.mock import patch
import zipfile

from websockets.exceptions import InvalidMessage

import config
from browser_probe import BrowserProbe, Page, revision
from tests.test_web_welcome_login import instrument_http
from tools import scene_browser, scene_hooks, scene_transitions
from tools.verify import browser_slot

TILE = (3222, 3218, 0)
FLOWERS, FIRE = 2732, 5249
PAVING_TILE = (3169, 3487, 0)
PAVING, CAMPFIRE = 16010, 49927


# Let the client resolve hits first. A terrain ray alone cannot predict the default action.
WALK_ROW = """(async () => {
    const {widgetMenuEntryAt} = await import(new URL('./widgets/gl/choose-option.js', location.href).href);
    const menu = testWidgetsOverlay()?.menu;
    if (!menu) return null;
    const row = menu.entries.findIndex(e => e.option === 'Walk here' && e.opcode === 23 &&
        e.tile?.x === 3222 && e.tile.y === 3218 && e.tile.plane === 0 && e.tile.worldViewId === undefined);
    if (row < 0) return null;
    const point = [menu.x + menu.width / 2, menu.y + 25 + (row - menu.scroll) * 15];
    return widgetMenuEntryAt(menu, ...point) === menu.entries[row] ? {row, point, opcode: menu.entries[row].opcode, plane: menu.entries[row].tile.plane} : null;
})()"""


class VisitPage(Page):
    def __init__(self):
        super().__init__()
        self.frames = deque(maxlen=120_000)


@contextmanager
def count_empty_handshakes(info):
    """Keep zero-byte connection closes in the manifest without hiding malformed requests."""
    logger = logging.getLogger("websockets.server")
    info["emptyHandshakes"] = 0

    def keep(record):
        if record.msg == "opening handshake failed" and record.exc_info:
            error = record.exc_info[1]
            if (isinstance(error, InvalidMessage) and isinstance(error.__cause__, EOFError)
                    and str(error.__cause__) == "connection closed while reading HTTP request line"):
                cause = error.__cause__.__cause__
                if isinstance(cause, EOFError) and str(cause) == "stream ends after 0 bytes, before end of line":
                    info["emptyHandshakes"] += 1
                    return False
        return True

    logger.addFilter(keep)
    try:
        yield
    finally:
        logger.removeFilter(keep)


def save(path, data):
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")


def schedule(selection):
    orders = ["before", "after"]
    for case in scene_transitions.CASES:
        if selection in ("transitions", case):
            yield "transitions", case, 0
    if selection == "checks":
        yield from schedule("reconnect")
        yield from schedule("paving")
    if selection == "paving":
        yield "paving", "live", 0
    if selection in ("healthy", "reconnect"):
        yield "reconnect", "healthy", FLOWERS
    if selection == "reconnect":
        yield "reconnect", "loss", FLOWERS
        yield "return", "empty", 0
    if selection == "followup":
        # Preserve the original repeat and pair order. Only the later visits get extra instrumentation.
        yield from list(schedule("series"))[:6]
        for order in orders:
            yield "picking", order, FIRE
        yield "recovery", "loss", FLOWERS
        yield "return", "empty", 0
        yield "items", "surface", FLOWERS
    if selection in ("all", "pilot"):
        for target in (FLOWERS, FIRE):
            for order in orders:
                yield "pilot", order, target
    if selection in ("all", "series"):
        for target in (FLOWERS, FIRE):
            for _ in range(2):
                yield "repeat", "before", target
            for pair in range(5):
                for order in orders[::1 if pair % 2 == 0 else -1]:
                    yield f"pair{pair+1}", order, target
    if selection in ("all", "extra"):
        for case in ("running", "prepare", "loss", "surface"):
            yield "extra", case, FLOWERS
        yield "extra", "expiry", FIRE


async def until(check, seconds=20):
    async with asyncio.timeout(seconds):
        while not check():
            await asyncio.sleep(.1)


@asynccontextmanager
async def lit_fire(game, port, modulus, tile):
    from engine.game.inv import _get_inv
    from engine.game.movement import telejump
    from net.native_client_r243 import NativeClientR243

    client = await NativeClientR243.connect("127.0.0.1", port, modulus, "log trial", "local-0b-fire")
    try:
        await client.initial_position()
        await until(lambda: game._players.get(client.player_index) and game._players[client.player_index].fully_ready)
        player = game._players[client.player_index]
        telejump(player, *tile)
        await asyncio.sleep(1.6)
        _get_inv(player)[:2] = [(1511, 1), (590, 1)]
        await client.if_buttont(149 << 16, 0, 1, 1511, 590)
        await until(lambda: game.loc_world.live_loc_is(*tile, FIRE) == (10, 1), 45)
        yield client, player
    finally:
        await client.close()
    await until(lambda: client.player_index not in game._players)


def action(game, record, name):
    from engine.game.movement import telejump

    player, = game._players.values()
    world = game.loc_world
    if name == "view":
        telejump(player, 3220, 3218, 0)
    elif name == "away":
        telejump(player, 3212, 3428, 0)
    elif name == "duplicate":
        world.place_loc(*TILE, FLOWERS, 10, 0)
    elif name == "replace":
        world.place_loc(*TILE, 1187, 10, 2)
    elif name == "delete":
        world.remove_loc(*TILE, 1187, 10, 2)
    elif name == "upstairs":
        for x, z in [(3209, 3217), (3209, 3218), (3213, 3216)]:
            game.ground_objs.add(1511, 1, x, z, level=1, tick=game.tick)
        telejump(player, 3211, 3219, 1)
    elif name == "return-upstairs":
        telejump(player, 3211, 3219, 1)
    elif name != "position":
        raise ValueError(name)
    ash = game.ground_objs.find(592, *TILE)
    state = dict(action=name, tick=game.tick, wallMs=time.time_ns() // 1_000_000,
                 pos=[player.cur_x, player.cur_z, player.cur_level],
                 loc=world._changes.get((*TILE, 2)), ashes=ash and [ash.count, ash.despawn_tick])
    if record.get("group") == "items":
        state["logs"] = [[item.uid, item.x, item.z, item.count] for item in game.ground_objs._by_uid.values()
                         if item.obj_id == 1511 and item.level == 1]
    if "observer" in record:
        state["monotonicMs"] = time.monotonic_ns() / 1e6
    record["actions"].append(state)
    return state


def traced_phase(sample):
    """Count a phase only when the selected pose and eligible draw can be joined to this input."""
    pose, draw, consume = sample.get("pose"), sample.get("draw"), sample.get("consume")
    if not (pose and draw and consume and sample.get("pointer") and sample.get("current") and sample.get("opened")
            and sample.get("menu") and sample.get("focus")):
        return None
    if (pose[0] == 475 and pose[2:] == [10, 1] and consume["point"] == sample["pointer"][1:3]
            and sample.get("fireDraw", [])[:2] == [consume["serial"], pose[1]]
            and draw[:4] == [consume["frame"], consume["serial"], consume["revision"], pose[1]]):
        return pose[1]


async def fire_clicks(page, out, record):
    """Aim at each pose without pausing animation. Keep every attempt, including late clicks."""
    await page.evaluate("""
        window.firePose = () => testCurrentScene().testLocAnimation(5249,3222,3218)?.frame;
        addEventListener("pointerdown", e => {
            if (window.traceClick) traceClick.pointer = [performance.now(),e.clientX,e.clientY,firePose(),frameNumber];
        }, true);
    """)
    attempts = record["fireClicks"] = []
    for label, x, y in (("edge", 586, 241), ("centre", 584, 263)):
        missing = set(range(5))
        lag = 0
        await page.mouse(x, y)
        await asyncio.sleep(.45)
        for attempt in range(15):
            desired = sorted(missing)[attempt % len(missing)]
            aim = (desired - lag) % 5
            await page.evaluate(f"window.traceClick = {{label:'{label}', desired:{desired}, aimFor:{aim}}}")
            await page.evaluate("""(async () => {
                const deadline = performance.now() + 1600;
                while (firePose() !== traceClick.aimFor && performance.now() < deadline)
                    await new Promise(resolve => setTimeout(resolve, 10));
                traceClick.aim = [performance.now(),firePose(),frameNumber];
            })()""")
            await page.mouse(x, y, "right")
            await asyncio.sleep(.6)
            sample = await page.evaluate("""(() => {
                const trace = window.traceClick;
                window.traceClick = undefined;
                trace.menu = testWidgetsOverlay()?.menu?.entries.map(e=>[e.option,e.targetId,e.tile?.x,e.tile?.y]);
                trace.focus = document.hasFocus();
                return trace;
            })()""")
            attempts.append(sample)
            frame = traced_phase(sample)
            # A slow renderer can consistently consume the event one pose later.
            if frame is not None and sample["aim"][1] in range(5):
                lag = (frame - sample["aim"][1]) % 5
            if frame in missing:
                missing.remove(frame)
                await page.shot(out / f"{label}-{frame}.png")
            await page.escape()
            await asyncio.sleep(.18)
            if not missing:
                break


async def exercise(page, game, out, record):
    case, target = record["case"], record["target"]
    group = record.get("group")

    ready = "waits" in record
    if ready:
        from tools import benchmark_ready as gates

    async def look(tag, photo=False):
        if "workload" in record:
            await page.check_focus()
        record["checks"][tag] = await page.evaluate("""(() => {
            const q = M.terrain.get(key0);
            return {
                t:performance.now(), serial:q?.auditSerial, tile:state0(q), desired:R.locMapRevisions.get(key0),
                heights:[[1,9,17],[1,9,18],[1,13,16],[0,22,18]].map(a=>q?.getObjSurfaceHeight(...a)),
                menu:testWidgetsOverlay()?.menu?.entries.map(e=>[e.option,e.targetId,e.tile?.x,e.tile?.y]),
                hover:R.osrsClient.menuActiveSimpleEntries.map(e=>[e.option,e.targetId,e.tile?.x,e.tile?.y]),
                focus:document.hasFocus(), masked:R.worldImageMasked, active:R.activeLocReloads.size,
                batches:R.pendingLocReloadBatches.size};
        })()""")
        if group == "items":
            record["checks"][tag]["items"] = await page.evaluate("""({
                frame:frameNumber, draws:window.logDraws,
                stacks:[...R.osrsClient.groundItems.getAllStacks()].filter(s=>s.itemId===1511 && s.tile.level===1)
            })""")
        if "observer" in record and tag in ("first", "early", "settled", "duplicate", "replacement"):
            from tools.benchmark_observer import metrics
            record.setdefault("metrics", {}).setdefault(tag, await metrics(page))
        if photo and "observer" not in record:
            await page.shot(out / f"{tag}.png")

    async def open_menu(point, tag):
        if ready:
            await gates.wait(page, game, tag, click=point)
        else:
            await page.mouse(*point, "right")
            await asyncio.sleep(.6)

    async def pick(loc_id, tag):
        point = await page.evaluate(f"testCurrentScene().testLocPoint({loc_id},3222,3218)")
        record["menus"].append([tag, loc_id, point])
        if point:
            await page.mouse(*point["point"])
            await asyncio.sleep(.45)
            await open_menu(point["point"], tag)
        await look(tag, True)
        await page.escape()
        if ready:
            await page.wait("!testWidgetsOverlay()?.menu", 5)

    expected = 1187 if case in ("running", "prepare") else target
    if expected:
        await page.wait(f"ev.some(e=>e[1]==='draw' && e[2][2].includes({expected}))")
    await look("first")
    await asyncio.sleep(3)
    await look("early")
    await asyncio.sleep(10)
    await look("settled", True)
    action(game, record, "view")
    if ready:
        await gates.wait(page, game, "view")
    else:
        await asyncio.sleep(2.4)
    if expected:
        await pick(expected, "target")
    if group == "picking":
        await fire_clicks(page, out, record)

    async def walk(result, prefix=""):
        start = len(record["walks"])
        point = await page.evaluate("""(() => {
            const scene = testCurrentScene();
            for (let y=300; y>=90; y-=5) for (let x=260; x<675; x+=5) {
                const tile = scene.tileAt(x,y);
                if (tile?.x===3222 && tile.z===3218 && document.elementFromPoint(x,y)?.tagName==='CANVAS')
                    return [x,y];
            }
        })()""")
        result["walkPoint"] = point
        if point:
            await page.mouse(25, 55)
            await asyncio.sleep(.65)
            await page.mouse(*point)
            await asyncio.sleep(.5)
            await look(prefix + "preClick")
            await open_menu(point, prefix + "walkMenu")
            await look(prefix + "walkMenu")
            choice = result["walkChoice"] = await page.evaluate(WALK_ROW)
            if choice:
                await page.mouse(*choice["point"], "left")
                if ready:
                    await gates.wait(page, game, prefix + "walk")
                else:
                    await asyncio.sleep(3.6)
            else:
                await page.escape()
        pos = action(game, record, "position")
        # The CDP read also drains walk packets delivered during the dwell.
        await look(prefix + "postClick")
        result["walkRange"] = [start, len(record["walks"])]
        result["walkConfirmed"] = bool(result.get("walkChoice") and len(record["walks"]) == start + 1
                                       and record["walks"][-1][1:] == list(TILE[:2]) and pos["pos"] == list(TILE))

    await walk(record)
    if case == "surface":
        action(game, record, "upstairs")
        await asyncio.sleep(4.5)
        await look("upstairs-before", True)
        # PlayerZoneUpdateProcessor subscribes only to the observer's current plane.
        action(game, record, "view")
        await until(lambda: (402, 402, 0) in next(iter(game._players.values())).visible_zone_keys)
        await asyncio.sleep(2)
        await look("downstairs")
    if target == FLOWERS and case not in ("running", "prepare"):
        action(game, record, "duplicate")
        await asyncio.sleep(1.6)
        await look("duplicate")
        await page.evaluate("window.cut=ev.length")
        if case == "loss":
            await page.evaluate("window.failNextMap=true")
        action(game, record, "replace")
        if case == "loss":
            await page.wait("ev.slice(cut).some(e=>e[1]==='injectedLoss')", 10)
            await asyncio.sleep(2)
            action(game, record, "replace")
            await asyncio.sleep(2)
            await look("failed", True)
        else:
            await page.wait("ev.slice(cut).some(e=>e[1]==='draw' && e[2][2].includes(1187))")
            await asyncio.sleep(.8)
            await look("replacement")
            if case != "surface":
                await pick(1187, "replacement")
        action(game, record, "delete")
        if case != "loss":
            await page.wait("ev.slice(cut).some(e=>e[1]==='draw' && e[2][0]>=3 && !e[2][2].length)")
        await asyncio.sleep(2)
        await look("deleted", True)
        if record.get("workload") == "edit":
            return
        if case == "surface":
            action(game, record, "return-upstairs")
            await asyncio.sleep(4.5)
            await look("upstairs-after", True)
            if group == "items":
                action(game, record, "position")
        if group in ("recovery", "reconnect"):
            for destination in ("away", "view"):
                action(game, record, destination)
                if ready:
                    await gates.wait(page, game, "travel-" + destination)
                else:
                    await asyncio.sleep(8)
                action(game, record, "position")
                await look("travel-" + destination, True)
    if group == "reconnect":
        # Exercise normal logout and the same page's worker pool before restarting Edge.
        retry = record["retry"] = {}
        await page.evaluate("R.osrsClient.requestLogout(); void 0")
        await page.wait("document.querySelector('#play')?.getClientRects().length", 30)
        await until(lambda: not game._players)
        await page.evaluate("""(() => {
            window.retryStart = ev.length;
            window.want = 0;
            window.replay = undefined;
            window.last0 = undefined;
            note("retry");
        })()""")
        await page.submit_login()
        await page.wait("""ev.slice(retryStart).some(e=>e[1]==='closed') ||
            (window.testWidgetRoot?.() === 378 && !document.querySelector('#session').hidden)""", 90)
        retry["closed"] = await page.evaluate("ev.slice(retryStart).some(e=>e[1]==='closed')")
        if not retry["closed"]:
            await page.dismiss_welcome()
            await page.wait("ev.slice(retryStart).some(e=>e[1]==='draw')", 90)
            await look("retry", True)
            await walk(retry, "retry-")
        else:
            await page.shot(out / "retry-closed.png")
    if case == "expiry":
        print("Waiting for fire and ashes to expire (about four minutes).", flush=True)
        await page.wait("ev.some(e=>e[1]==='draw' && e[2][0]>=2 && !e[2][2].length)", 160)
        action(game, record, "position")
        await look("expiry", True)
        await asyncio.sleep(123)
        action(game, record, "position")
        await look("after-ash", True)


async def paving(page, game, port, modulus, out, record):
    """Observe the playable surface above raw plane-zero paving through campfire expiry."""
    from engine.game.inv import _get_inv
    from engine.game.movement import telejump

    observer, = game._players.values()
    world = game.loc_world
    x, z, level = PAVING_TILE
    record["tile"] = PAVING_TILE
    await page.evaluate("""(() => {
        window.key0 = '49,54';
        window.last0 = undefined;
        window.state0 = q => q ? [q.locRevision, q.reloadVersion,
            Array.from(q.getLocIdsAtLocal(0,33,31)), Array.from(q.getLocTypeRotsAtLocal(0,33,31)),
            q.getCollisionFlag(0,33,31)] : null;
        note('paving', key0);
        window.cut = ev.length; window.priorSerial = null;
    })()""")
    telejump(observer, x-2, z, level)
    await until(lambda: (x >> 3, z >> 3, level) in observer.visible_zone_keys)

    async def sample(tag, loc):
        ash = game.ground_objs.find(592, *PAVING_TILE)
        record["actions"].append(dict(action=tag, tick=game.tick, wallMs=time.time_ns() // 1_000_000,
            pos=[observer.cur_x, observer.cur_z, observer.cur_level], loc=world._changes.get((*PAVING_TILE, 2)),
            paving=world.live_loc_is(*PAVING_TILE, PAVING), ttl=world.remaining_ticks(*PAVING_TILE, 10),
            collision=world.collision.get(*PAVING_TILE), ash=ash and [ash.uid, ash.count, ash.despawn_tick]))
        # Wait for any new publication, even when it contains an unexpected object.
        await page.wait("ev.slice(cut).some(e=>e[1]==='draw' && e.at(-1)!==priorSerial)", 60)
        point = await page.evaluate(f"testCurrentScene().testLocPoint({loc},{x},{z})")
        record["menus"].append([tag, loc, point])
        if point:
            await page.mouse(*point["point"], "right")
            await asyncio.sleep(.6)
        record["checks"][tag] = await page.evaluate("""(() => {
            const q=M.terrain.get(key0);
            return {t:performance.now(), frame:frameNumber, serial:q?.auditSerial, tile:state0(q),
                desired:R.locMapRevisions.get(key0), masked:R.worldImageMasked,
                bridge:q?.isBridgeSurface(0,33,31), flags:[0,1,2,3].map(h=>q?.getTileRenderFlag(h,33,31)),
                menu:testWidgetsOverlay()?.menu?.entries.map(e=>[e.option,e.targetId,e.tile?.x,e.tile?.y]),
                hover:R.osrsClient.menuActiveSimpleEntries.map(e=>[e.option,e.targetId,e.tile?.x,e.tile?.y])};
        })()""")
        await page.shot(out / f"{tag}.png")
        if point:
            await page.escape()
        await page.evaluate("window.priorSerial=M.terrain.get(key0).auditSerial; window.cut=ev.length")

    await sample("base", PAVING)
    async with lit_fire(game, port, modulus, PAVING_TILE) as (client, player):
        await sample("lit", FIRE)
        telejump(player, x-1, z, level)
        await asyncio.sleep(1.6)
        _get_inv(player)[:2] = [(1511, 1), (590, 1)]
        await client.oploct(149 << 16, 0, 1511, FIRE, x, z)
        await until(lambda: world.live_loc_is(*PAVING_TILE, CAMPFIRE) == (10, 1))
        await sample("converted", CAMPFIRE)
    print("Waiting for natural campfire expiry (about a minute).", flush=True)
    await until(lambda: world.live_loc_is(*PAVING_TILE, CAMPFIRE) == (None, None), 100)
    await sample("expired", PAVING)


def recovery_jobs(trace):
    """Retain map job IDs and their request terminals, without payloads or unrelated browser events."""
    fields = ("t", "type", "id", "parent", "key", "worker", "message", "reason")
    return [{k: event[k] for k in fields if k in event} for event in trace
            if event["type"] in ("request", "terminal") or
            (event.get("op") == "map" and event["type"] in ("queue", "send", "reply", "workerEnd", "queueEnd"))]


async def capture(game, port, modulus, cache, out, record, profile=None, *, probe=None):
    from net import browser_server

    if probe is None:
        probe = BrowserProbe("edits")
    probe.environment.update(worldWorkers=game.world_workers, workerSource=game.world_worker_source,
                             assetWorkers=2, visit=out.name)
    hook = scene_hooks.hook(instrument_http(browser_server.handle_http), record["case"], record["target"],
                            record.get("group"))
    probe.start()
    try:
        with patch("browser_probe.Page", VisitPage), patch.object(browser_server, "handle_http", hook):
            async with browser_server.serve_browser(8080, port, modulus, game=game, cache_dir=cache, probe=probe):
                async with scene_browser.browser(record, profile) as page:
                    try:
                        if "observer" in record:
                            from tools import benchmark_observer
                            await benchmark_observer.begin(page)
                        if record["group"] == "transitions":
                            await scene_transitions.exercise(page, game, out, record, until)
                        elif record["group"] == "paving":
                            await paving(page, game, port, modulus, out, record)
                        else:
                            await exercise(page, game, out, record)
                    finally:
                        record["observed"] = await page.evaluate("""(async()=>({
                            events:window.ev, origin:performance.timeOrigin, focusLog,
                            hashes:await Promise.all(window.sums??[]), ua:navigator.userAgent,
                            cores:navigator.hardwareConcurrency, currentFocus:document.hasFocus(), dpr:devicePixelRatio
                        }))()""")
                        # Freeze the acknowledged final batch before page closure can emit a blur sample.
                        await probe.drain()
                        if "observer" in record:
                            from tools import benchmark_observer
                            await benchmark_observer.finish(page)
                        if "workload" in record and sys.exception() is None:
                            await page.check_focus(final=True)
                        for connection in list(probe.clients):
                            await connection.close()
    finally:
        if record.get("group") in ("recovery", "reconnect", "transitions") and len(probe.pages) == 1:
            record["recoveryJobs"] = recovery_jobs(probe.pages[0].trace)
        save(out / "visit.json", record)
        with (out / "local.log").open("w", encoding="utf-8") as log, redirect_stdout(log):
            path = probe.finish(out)
        if len(probe.pages) == 1:
            fields = ["t", "state", "active", "gap", "spacing", "cpu", "limit", "fps"]
            save(out / "frame-window.json", dict(fields=fields, frames=[
                [e.get(k) for k in fields] for e in probe.pages[0].frames]))
    return json.loads(path.read_text(encoding="utf-8"))


def quality(data, visit):
    page, = data["pages"]
    observed = visit["observed"]
    events = observed["events"]
    flags = [key for key in ("dropped", "lostTrace", "lostTransitions", "lostFrames", "openJobs", "openRequests",
                            "openHold") if page.get(key)]
    for key in ("sequenceGaps", "correlationOverflow"):
        if page["counts"].get(key):
            flags.append(key)
    if not page["final"] or data["errors"]:
        flags.append("incomplete report")
    if visit.get("group") not in ("paving", "transitions") and not visit.get("walkConfirmed"):
        flags.append("walk unconfirmed")
    if visit.get("npcOptions"):
        flags.append("unexpected NPC action")
    if visit["errors"]:
        flags.append("page error")
    if not observed["currentFocus"] or any(hidden or not focused for _, _, hidden, focused in observed["focusLog"]):
        flags.append("review focus")
    if visit["case"] == "loss" and not any(e[1] == "injectedLoss" for e in events):
        flags.append("failure not delivered")
    if visit.get("group") == "reconnect" and visit.get("workload") != "edit":
        retry = visit.get("retry", {})
        if (not visit.get("logout") or [w for _, w in visit.get("logins", [])] != [False, True]
                or not any(e[1] == "reinit" and e[2] for e in events)):
            flags.append("review session history")
        if retry.get("closed"):
            flags.append("reconnect closed")
        elif (not retry.get("walkConfirmed") or visit["checks"]["retry"]["tile"][2]
              or not any(e[1] == "rebound" for e in events)):
            flags.append("review reconnect")
    if visit.get("group") == "return":
        if visit.get("profile") and not any(s.get("usage") for s in page["settings"] if s["type"] == "storage"):
            flags.append("review retained profile")
        tile = visit["checks"]["postClick"]["tile"]
        if not visit.get("welcome") or not tile or tile[2]:
            flags.append("review returning account")
    elif not visit["packets"]:
        flags.append("missing packets")
    if visit.get("group") == "picking":
        for label in ("edge", "centre"):
            samples = [c for c in visit["fireClicks"] if c["label"] == label]
            phases = {traced_phase(c) for c in samples}
            if phases != set(range(5)):
                flags.append(f"review {label} poses")
            for sample in samples:
                hit = any(h[:4] == [FIRE, *TILE] for h in sample.get("hits", []))
                examine = ["Examine", FIRE, *TILE[:2]] in (sample.get("menu") or [])
                if hit != examine or (label == "centre" and not hit):
                    flags.append(f"review {label} menu")
                    break
    if visit.get("group") == "items":
        if not any(logs for _, logs in visit.get("logSnapshots", [])):
            flags.append("missing item snapshots")
        for tag in ("upstairs-before", "upstairs-after"):
            check = visit["checks"][tag]
            items = check["items"]
            draws = (items.get("draws") or {}).values()
            if len(items["stacks"]) != 3 or sum(d["frame"] == items["frame"] for d in draws) != 3:
                flags.append(f"review {tag} draws")
    if visit.get("group") == "paving":
        for tag, loc in (("base", PAVING), ("lit", FIRE), ("converted", CAMPFIRE), ("expired", PAVING)):
            check = visit["checks"][tag]
            # Cache 2796 links plane 1 down here. The raw paving lies below the playable slot.
            expected = [[], []] if loc == PAVING else [[loc], [74]]
            if (not check["bridge"] or not (check["flags"][1] & 2) or check["masked"]
                    or not check["tile"] or check["tile"][2:4] != expected):
                flags.append(f"review {tag} placement")
            if loc != PAVING and ["Examine", loc, *PAVING_TILE[:2]] not in (check.get("menu") or []):
                flags.append(f"review {tag} menu")
        before, after = (visit["checks"][tag]["serial"] for tag in ("base", "expired"))
        if before == after or observed["hashes"][before-1] != observed["hashes"][after-1]:
            flags.append("review paving restoration")
        if not visit["actions"][-1]["ash"]:
            flags.append("missing ashes")
    forced = visit.get("group") not in ("return", "paving", "transitions") and visit["case"] != "natural"
    expected = [visit["case"] != "before"] if forced else []
    if [e[2] for e in events if e[1] == "deliver"] != expected:
        flags.append("wrong delivery order")
    setup = next(e for e in events if e[1] == "setup")
    first = next(e for e in events if e[1] == "draw")
    if first[4:6] != [25, 23] or setup[4] != 3 or setup[5] or observed["dpr"] != 1:
        flags.append("check graphics")
    if os.name == "nt" and "3060 ti" not in str(setup[-1]).lower():
        flags.append("check GPU")
    if visit.get("group") == "transitions":
        flags.extend(scene_transitions.review(visit))
        installs = [e[-1] for e in events if e[1] == "install"]
    else:
        installs = [e[-1] for e in events if e[1] == "install" and e[2][0] == 1]
    return dict(flags=flags, workers=setup[4], gpu=setup[-1], distance=first[4], lod=first[5],
                installs=installs)


@asynccontextmanager
async def local_world(cache, temp):
    from api.grand_exchange import ge_price_manager
    from game_server import OsrsServer
    from net.crypto import get_modulus_hex

    with patch.object(config, "SAVES_DIR", temp / "saves"), patch.object(
            ge_price_manager, "PRICE_FILE", str(temp / "ge.json")):
        server = OsrsServer(cache, host="127.0.0.1", port=0, rsa_key_path=temp / "key.pem")
        try:
            await server.start()
            yield server.game, server._server.sockets[0].getsockname()[1], int(get_modulus_hex(server.rsa_key), 16)
        finally:
            await server.stop()


def prepare_gc():
    gc.set_threshold(max(gc.get_threshold()[0], 100_000), *gc.get_threshold()[1:])


async def run(cache, folder, info, temp):
    async with local_world(cache, temp) as server:
        await visits(*server, cache, folder, info, temp)


async def visits(game, port, modulus, cache, folder, info, temp, *, probe=None):
    world = game.loc_world
    retained_profile = None
    for index, (group, case, target) in enumerate(info["plan"], 1):
        name = f"{index:02d}-{group}-{case}-{target}"
        if probe is None:
            print(f"[{index}/{len(info['plan'])}] {name}", flush=True)
        out = folder / name
        out.mkdir()
        await until(lambda: not game._players)
        # Reopen the loss account in a fresh browser after the server deletion.
        if group != "return":
            game.character_repository.save_dir = str(temp / name)
        old = world._changes.get((*TILE, 2))
        if probe is not None:
            probe.environment["initialActors"] = dict(players=len(game._players),
                                                      npcs=len(game.npc_world.npcs))
            probe.environment["initialSlot"] = world.live_loc_is(*TILE, FLOWERS)
            if old or probe.environment["initialSlot"] != (None, None):
                raise ValueError("Expected an empty benchmark tile")
        if old and not old.get("deleted"):
            world.remove_loc(*TILE, old["id"], old["shape"], old["angle"])
            await asyncio.sleep(.8)
        if target == FIRE:
            async with lit_fire(game, port, modulus, TILE):
                pass
        elif target == FLOWERS:
            world.place_loc(*TILE, FLOWERS, 10, 0)
        visit = dict(group=group, case=case, target=target, tick=game.tick, ttl=world.remaining_ticks(*TILE, 10),
                     wallMs=time.time_ns() // 1_000_000, packets=[], walks=[], errors=[],
                     actions=[], menus=[], checks={})
        profile = None
        if group == "reconnect" and case == "loss":
            retained_profile = temp / "loss-profile"
            retained_profile.mkdir()
            profile = retained_profile
        elif group == "return":
            profile = retained_profile
        if profile:
            visit["profile"] = profile.name
        if probe is not None:
            if Path(game.character_repository.save_dir).exists():
                raise ValueError("Expected a fresh account directory")
            if getattr(probe, "observer", None):
                visit["observer"] = probe.observer
                if "workload" in info:
                    visit.update(workload=info["workload"], focus=info["focus"])
                    if "readiness" in info:
                        visit.update(waits={}, positionTicks=[])
            visit["startup"] = {}
            profile = temp / "profile"
            profile.mkdir()
        data = await capture(game, port, modulus, cache, out, visit, profile, probe=probe)
        if visit.get("observer") in ("external", "minimal"):
            # The B2 offline reader validates these controls without the detailed collector.
            result = {"flags": ["unexpected collector"] if data["pages"] or data["errors"] else []}
        else:
            result = quality(data, visit)
        info["results"][name] = result
        print("  " + (", ".join(result["flags"]) or "Recorded"), flush=True)
        if group == "pilot" and result["flags"]:
            raise RuntimeError("Review pilot before further visits")


def archive(folder, info):
    save(folder / "manifest.json", info)
    path = folder.with_suffix(".zip")
    with zipfile.ZipFile(path, "x", zipfile.ZIP_DEFLATED) as output:
        for file in sorted(folder.rglob("*")):
            if file.is_file() and (file.name in ("manifest.json", "visit.json", "frame-window.json")
                                   or file.name.endswith(("-compact.json", ".png"))):
                output.write(file, file.relative_to(folder))
    with zipfile.ZipFile(path) as output:
        if output.testzip():
            raise RuntimeError("Archive integrity failure")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", default="all", choices=(
        "all", "pilot", "series", "extra", "followup", "healthy", "reconnect", "paving", "checks",
        "transitions", *scene_transitions.CASES))
    parser.add_argument("--cache", type=Path, default=config.default_cache_dir())
    args = parser.parse_args()
    folder = config.LOGS_DIR / f"scene-0B-{datetime.now():%Y%m%d-%H%M%S}"
    folder.mkdir(parents=True)
    info = dict(commit=revision(), plan=list(schedule(args.only)), python=sys.version, platform=platform.platform(),
                cores=os.cpu_count(), gil=getattr(sys, "_is_gil_enabled", lambda: True)(), finished=False,
                mode="Edge diagnostic" if os.name == "nt" else "Software diagnostic", results={})
    try:
        from api.cache.cache_installer import validate_cache_directory

        scene_browser.executable()
        validate_cache_directory(args.cache)
        if os.name == "nt" and info["gil"]:
            raise RuntimeError("Start with py -V:3.15t -m tools.scene_probe")
        print("Preparing local world. Keep the browser in front and let the probe control it.", flush=True)
        prepare_gc()
        with browser_slot(), count_empty_handshakes(info), TemporaryDirectory(
                prefix="scene0b-", ignore_cleanup_errors=True) as directory:
            asyncio.run(run(args.cache, folder, info, Path(directory)))
        info["finished"] = True
    except (Exception, KeyboardInterrupt) as error:
        info["error"] = f"{type(error).__name__}: {error}"
        print(info["error"], flush=True)
        return 1
    finally:
        path = archive(folder, info)
        print("Complete" if info["finished"] else "Partial", "- upload only", path, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
