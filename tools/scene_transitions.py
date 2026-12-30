"""Stage 0B ordinary edit controls. Run through tools.scene_probe only."""

import asyncio
import json
import time

# id, world X, world Z, shape, rotation. Keep both anchors when a wall moves.
DOORS = ((1524, 3243, 3216, 0, 3), (1521, 3244, 3216, 0, 3))
OPEN_DOORS = ((1525, 3243, 3215, 0, 0), (1522, 3244, 3215, 0, 2))
GATE = ((12986, 3213, 3261, 0, 0), (12987, 3213, 3262, 0, 0))
OPEN_GATE = ((12988, 3212, 3261, 0, 3), (12989, 3211, 3261, 0, 3))
TREE = (1276, 3217, 3241, 10, 1)
STUMP = (1342, *TREE[1:])
ROCK = (10943, 3228, 3144, 10, 2)
EMPTY = (11391, *ROCK[1:])
DOOR = (1535, 3225, 3240, 0, 2)
OPEN = (1536, 3226, 3240, 0, 3)

# The observer starts on a known walkable tile beside each fixture.
CASES = {
    "doors": ((3244, 3214), DOORS, OPEN_DOORS),
    "gate": ((3214, 3261), GATE, OPEN_GATE),
    "tree": ((3217, 3240), (TREE,), (STUMP,)),
    "copper": ((3229, 3144), (ROCK,), (EMPTY,)),
    "mixed": ((3222, 3240), (DOOR, TREE), (OPEN, STUMP)),
}

# Read published minimap data without requesting a missing floor or changing LRU order.
WATCH = """([anchors,tiles]) => {
    window.key0 = [anchors[0][0] >> 6, anchors[0][1] >> 6].join(',');
    window.last0 = undefined;
    window.auditPicks = [];
    window.state0 = q => {
        if (!q) return null;
        const client = R.osrsClient;
        const floor = client.minimapFloors.get(client.getMinimapFloorKey(q.x>>6,q.z>>6,0));
        const slots = [], walls = [], sprites = [], ground = [];
        for (const [x,z] of anchors) {
            const u=x-q.x, v=z-q.z;
            const ids=q.getLocIdsAtLocal(0,u,v), types=q.getLocTypeRotsAtLocal(0,u,v);
            ids.forEach((id,i)=>slots.push([id,x,z,types[i]&63,types[i]>>6]));
            const layer=floor?.layer;
            for (let i=0;i<layer?.walls.length;i+=4)
                if (layer.walls[i]===u && layer.walls[i+1]===v)
                    walls.push([x,z,layer.walls[i+2],layer.walls[i+3]]);
            for (let i=0;i<layer?.sprites.length;i+=6)
                if (layer.sprites[i+1]===u && layer.sprites[i+2]===v)
                    sprites.push(Array.from(layer.sprites.subarray(i,i+6)));
            const offset=2*(v*64+u);
            ground.push([x,z,q.getTileRenderFlag(0,u,v),q.getObjSurfaceHeight(0,u,v),
                floor?.terrain[offset],floor?.terrain[offset+1]]);
        }
        const collision=tiles.map(([x,z])=>q.getCollisionFlag(0,x-q.x,z-q.z));
        return {revision:q.locRevision,version:q.reloadVersion,slots,collision,ground,walls,sprites,
            tracks:q.sceneryAnimations.length,fireplace:testCurrentScene().testLocAnimation(24970,3205,3221)};
    };
}"""

# Keep the ray associated with the first eligible draw, even if resolution is late.
FIRST_PICK = """
if (window.auditPoint && window.auditPicks) {
    const a={frame:frameNumber, serial:q0.auditSerial, point:window.auditPoint};
    auditPicks.push(a);
    Promise.resolve(testCurrentScene().testLocsAt(...a.point)).then(hits=>{
        a.endFrame=frameNumber;
        a.current=terrain.get(key0)?.auditSerial===a.serial;
        a.hits=hits.map(h=>[h.interactId,h.tileX,h.tileY,h.locLevel]);
    }).catch(error=>a.error=String(error));
}
"""

CHOOSE = """async ([option,id,x,z]) => {
    const {widgetMenuEntryAt} = await import(new URL('./widgets/gl/choose-option.js',location.href).href);
    const menu=testWidgetsOverlay()?.menu;
    if (!menu) return null;
    const entries=menu.entries.map(e=>[e.option,e.opcode,e.targetId,e.tile?.x,e.tile?.y,e.tile?.plane]);
    const row=menu.entries.findIndex(e=>e.option===option && e.opcode===3 && e.targetId===id &&
        e.tile?.x===x && e.tile.y===z && e.tile.plane===0 && e.worldViewId===undefined);
    if (row<0) return {entries};
    const point=[menu.x+menu.width/2, menu.y+25+(row-menu.scroll)*15];
    return widgetMenuEntryAt(menu,...point)===menu.entries[row] ? {entries,row,point} : {entries};
}"""


def live(world, locs):
    return [loc for loc in locs if world.live_loc_is(loc[1], loc[2], 0, loc[0]) == loc[3:]]


async def exercise(page, game, out, record, until):
    from engine.game.inv import _get_inv
    from engine.game.movement import telejump

    player, = game._players.values()
    world = game.loc_world
    case = record["case"]
    origin, base, changed = CASES[case]
    locs = base + changed
    anchors = sorted({loc[1:3] for loc in locs})
    tiles = record["tiles"] = sorted({(x+dx, z+dz) for x, z in anchors
                                     for dx in (-1, 0, 1) for dz in (-1, 0, 1)})
    record["base"], record["changed"] = base, changed
    await page.evaluate(f"({WATCH})({json.dumps([anchors, tiles])})")

    def server(tag):
        record["actions"].append(dict(action=tag, tick=game.tick, wallMs=time.time_ns() // 1_000_000,
            pos=[player.cur_x, player.cur_z, player.cur_level], live=live(world, locs),
            ttl=[world.remaining_ticks(x, z, 0, shape) for _, x, z, shape, _ in base],
            collision=[world.collision.get(x, z, 0) for x, z in tiles]))

    async def travel(dest, tag):
        telejump(player, *dest, 0)
        await until(lambda: all((x >> 3, z >> 3, 0) in player.visible_zone_keys for x, z in anchors))
        await page.wait(f"String(window.auditPosition)==='{dest[0]},{dest[1]},0' && M.terrain.has(key0)", 60)
        await asyncio.sleep(2.5)
        server(tag)

    async def sample(tag, previous=None):
        if previous is not None:
            await page.wait(f"ev.some(e=>e[1]==='draw' && e.at(-1)>{previous})", 30)
        check = await page.evaluate("""(() => {
            const q=M.terrain.get(key0);
            return {t:performance.now(), frame:frameNumber, serial:q?.auditSerial, tile:state0(q),
                desired:R.locMapRevisions.get(key0)??0, visible:M.visibleMaps.includes(q),
                active:R.activeLocReloads.size, batches:R.pendingLocReloadBatches.size,
                masked:R.worldImageMasked, focus:document.hasFocus()};
        })()""")
        record["checks"][tag] = check
        await page.shot(out / f"{tag}.png")
        return check["serial"]

    async def click(option, targets):
        for loc, x, z, *_ in targets:
            hit = await page.evaluate(f"testCurrentScene().testLocPoint({loc},{x},{z})")
            attempt = dict(option=option, target=[loc, x, z], hit=hit)
            record["menus"].append(attempt)
            if not hit:
                continue
            await page.mouse(*hit["point"], "right")
            await asyncio.sleep(.55)
            args = json.dumps([option, loc, x, z])
            choice = attempt["choice"] = await page.evaluate(f"({CHOOSE})({args})")
            if choice and "point" in choice:
                await page.evaluate(f"window.auditPoint={json.dumps(hit['point'])}")
                count = len(record.get("locOptions", []))
                await page.mouse(*choice["point"], "left")
                await page.wait("!testWidgetsOverlay()?.menu", 5)
                await asyncio.sleep(.15)
                await page.evaluate("void 0")
                if [a[1:] for a in record.get("locOptions", [])[count:]] != [[loc, 1, x, z]]:
                    raise RuntimeError("Missing or unexpected outbound loc action")
                return
            await page.escape()
            await asyncio.sleep(.2)
        raise RuntimeError(f"No visible {option} row for {targets}")

    await travel(origin, "base")
    serial = await sample("base")
    if case == "mixed":
        # Same server turn, different geometry groups. No gameplay operation combines these.
        def swap(old, new):
            for (loc, x, z, shape, rot), (other, u, v, _, angle) in zip(old, new):
                world.swap_loc(x, z, 0, loc, shape, rot, other, u, v, to_angle=angle)

        swap(base, changed)
        server("changed")
        serial = await sample("changed", serial)
        revision = record["checks"]["changed"]["desired"]
        swap(changed, base)
        server("reverse")
        await page.wait(f"ev.some(e=>e[1]==='build' && e[2]!=null && e[4]>{revision})", 10)
        telejump(player, 3212, 3428, 0)
        server("depart")
        await page.evaluate("note('departRequested')")
        await page.wait("String(window.auditPosition)==='3212,3428,0' && !M.terrain.has(key0)", 45)
        await page.evaluate("note('awayReady')")
        await page.shot(out / "away.png")
        await travel(origin, "restored")
        await sample("restored", serial)
    else:
        if case in ("tree", "copper"):
            tool, option = (1351, "Chop down") if case == "tree" else (1265, "Mine")
            _get_inv(player)[0] = (tool, 1)
            await click(option, base)
        else:
            await click("Open", base)
        await until(lambda: live(world, locs) == list(changed), 60)
        server("changed")
        serial = await sample("changed", serial)
        if case in ("doors", "gate"):
            await click("Close", changed[::-1])
        await until(lambda: live(world, locs) == list(base), 75)
        server("restored")
        await sample("restored", serial)
    await asyncio.sleep(.7)
    record["picks"] = await page.evaluate("auditPicks")


def received(visit, base, changed):
    """Check wire bodies and decoded absolute anchors. Ignore earlier zone replay."""
    from net.zone_codecs import build_loc_add_change, loc_del

    events = visit["observed"]["events"]
    packets = [(kind, body) for _, kind, body in visit["packets"] if kind in ("loc_del", "loc_add_change_v3")]
    decoded = [e for e in events if e[1] in ("del", "add")]
    if len(decoded) != len(packets):
        return False
    checks = visit["checks"]
    start, middle, end = (checks[tag]["t"] for tag in ("base", "changed", "restored"))
    end = next((e[0] for e in events if e[1] == "departRequested"), end)
    anchors = {loc[1:3] for loc in base + changed}
    # Match each wire body to its decode in order. Zone grouping may reorder leaves.
    for old, new, lo, hi in ((base, changed, start, middle), (changed, base, middle, end)):
        actual = []
        for e, packet in zip(decoded, packets):
            index = 2 if e[1] == "del" else 3
            if lo < e[0] <= hi and tuple(e[index:index+2]) in anchors:
                actual.append((e[1:], packet))
        expected = []
        for _, x, z, shape, rot in old:
            body = loc_del(x, z, shape, rot)[1].hex()
            expected.append((["del", x, z, 0, shape, rot], ("loc_del", body)))
        for loc, x, z, shape, rot in new:
            body = build_loc_add_change(loc, x, z, shape, rot)[1].hex()
            expected.append((["add", loc, x, z, 0, shape, rot, 31], ("loc_add_change_v3", body)))
        if sorted(actual) != sorted(expected):
            return False
    return True


def review(visit):
    """Compare ordered server samples with independent published tile and packet evidence."""
    flags = []
    case = visit["case"]
    _, base, changed = CASES[case]
    events = visit["observed"]["events"]
    actions = {a["action"]: a for a in visit["actions"]}
    checks = visit["checks"]
    if not received(visit, base, changed):
        flags.append("review edit packets")
    count = 0 if case == "mixed" else 1 if case in ("tree", "copper") else 2
    if len(visit.get("locOptions", [])) != count or visit["walks"]:
        flags.append("review outgoing actions")
    previous = 0
    for tag, expected in (("base", base), ("changed", changed), ("restored", base)):
        action, check = actions[tag], checks[tag]
        tile, serial = check["tile"], check["serial"]
        slots = sorted(tuple(loc) for loc in tile["slots"] if loc[3] in (0, 10))
        if slots != sorted(expected) or [tuple(loc) for loc in action["live"]] != list(expected):
            flags.append(f"review {tag} placement")
        if (not check["visible"] or check["masked"] or not check["focus"] or serial <= previous
                or tile["revision"] != check["desired"] or check["active"] or check["batches"]):
            flags.append(f"review {tag} publication")
        previous = serial
        # The low nine bits describe movement, the next nine projectile clipping.
        for label, mask in (("movement", 0x1ff), ("projectile", 0x3fe00)):
            if any(b is None or (a ^ b) & mask for a, b in zip(action["collision"], tile["collision"], strict=True)):
                flags.append(f"review {tag} {label}")
        if any(row[-1] is None for row in tile["ground"]):
            flags.append(f"missing {tag} floor")
        if tag != "base":
            draws = [e for e in events if e[1] == "draw" and e[-1] == serial]
            if not draws or draws[0][2]["slots"] != tile["slots"]:
                flags.append(f"review {tag} draw")
            if case != "mixed":
                pick = next((p for p in visit["picks"] if p["serial"] == serial), None)
                stale = base if tag == "changed" else changed
                if (not draws or not pick or not pick.get("current") or "hits" not in pick
                        or pick["frame"] != draws[0][-2] or pick["endFrame"] != pick["frame"]
                        or any([loc, x, z, 0] in pick["hits"] for loc, x, z, *_ in stale)):
                    flags.append(f"review {tag} pick")
    for field in ("slots", "ground", "walls", "sprites", "collision", "tracks"):
        if checks["base"]["tile"][field] != checks["restored"]["tile"][field]:
            flags.append(f"review restored {field}")
    if case in ("tree", "copper"):
        ttl, = actions["changed"]["ttl"]
        if not ttl or actions["restored"]["tick"] - actions["changed"]["tick"] != ttl:
            flags.append("review respawn")
    if case == "mixed":
        builds = [e for e in events if e[1] == "build" and e[2] is not None
                  and e[4] > checks["base"]["desired"]]
        if len(builds) < 2 or any(e[5] for e in builds):
            flags.append("review mixed dispatch")
        if not reversal_in_flight(events, checks["changed"]["desired"]):
            flags.append("review reversal overlap")
    return flags


def reversal_in_flight(events, revision):
    """Do not credit travel after the reversal worker has already replied."""
    reversing = False
    pending = set()
    for event in events:
        kind = event[1]
        if kind == "build":
            reversing = event[2] is not None and event[4] > revision
        elif kind == "send" and reversing:
            pending.add(tuple(event[2:4]))
        elif kind in ("reply", "abort"):
            pending.discard(tuple(event[2:4]))
        elif kind == "departRequested":
            return bool(pending)
    return False
