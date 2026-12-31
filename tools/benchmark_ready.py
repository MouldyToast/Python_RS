"""B2B only. Collect fresh frame, position and menu evidence for each driver wait."""

import asyncio
import json
from time import monotonic

from tools.benchmark_evidence import check

POLICY = dict(timeoutSeconds=20, pollMs=100, stableMs=150, travelMs=3000)
VIEW = [3220, 3218, 0]
TILE = [3222, 3218, 0]
AWAY = [3212, 3428, 0]

# Expected destination, installed revision and corresponding observation, in order.
EDIT = {
    "view": (VIEW, 1, "target"),
    "target": (VIEW, 1, "target"),
    "walkMenu": (VIEW, 1, "walkMenu"),
    "walk": (TILE, 1, "postClick"),
    "replacement": (TILE, 2, "replacement"),
}
TRAVEL = {
    "travel-away": (AWAY, 0, "travel-away"),
    "travel-view": (VIEW, 4, "travel-view"),
    "retry-walkMenu": (VIEW, 6, "retry-walkMenu"),
    "retry-walk": (TILE, 6, "retry-postClick"),
}

# Record only while a gate is armed. A held callback skips this hook and
# advances frameNumber, breaking the consecutive draw run on the next draw.
DRAW = """
const gate = window.benchmarkGate;
if (gate) {
    const [x,z,plane] = gate.pos;
    const key = (x >> 6) + "," + (z >> 6);
    const square = terrain.get(key);
    const now = performance.now();
    const menu = testWidgetsOverlay()?.menu;
    const eligible = squareReady && !renderer.worldImageMasked && mapManager.isSceneReady() &&
        position.x === x && position.z === z && level === plane &&
        Math.round(renderer.followCamFocalXSub) === (x+.5)*128 &&
        Math.round(renderer.followCamFocalZSub) === (z+.5)*128 &&
        mapManager.targetMapKeys.has(key) && square && !square.farOnly &&
        mapManager.getMapForWorldTile(x,z) === square && mapManager.visibleMaps.includes(square) &&
        (square.locRevision ?? 0) === gate.revision && (renderer.locMapRevisions.get(key) ?? 0) === gate.revision &&
        !renderer.activeLocReloads.size && !renderer.pendingLocReloadBatches.size &&
        renderer.interactionView?.view === view && renderer.interactionView.rawPlane === plane &&
        !renderer.pendingInteractionClick && !!menu === gate.menu &&
        (key === key0 ? q0.auditSerial === sums.length : !q0);
    if (!eligible || gate.last !== frameNumber-1 || gate.square !== square ||
        gate.grid !== mapManager.gridRevision || gate.open !== menu) gate.first = undefined;
    if (eligible) {
        gate.key = key;
        gate.first ??= [frameNumber, now];
        gate.last = frameNumber;
        gate.end = now;
        gate.square = square;
        gate.grid = mapManager.gridRevision;
        gate.open = menu;
    }
}
"""

SAMPLE = """(() => {
    const g = benchmarkGate;
    if (!g.first || g.last !== frameNumber || R.worldImageMasked ||
        M.gridRevision !== g.grid || M.getMapForWorldTile(...g.pos) !== g.square ||
        !M.isSceneReady() || R.pendingInteractionClick || g.open !== testWidgetsOverlay()?.menu ||
        R.activeLocReloads.size || R.pendingLocReloadBatches.size ||
        (R.locMapRevisions.get(g.key) ?? 0) !== g.revision) return null;
    return {first:g.first, last:[g.last,g.end], grid:g.grid, revision:g.square.locRevision ?? 0,
        serial:g.square.auditSerial ?? null, at:performance.now()};
})()"""


def instrument_draw(body):
    from tools.benchmark_observer import replace_once
    marker = "const q0=terrain.get(key0);"
    return replace_once(body, marker, marker + DRAW)


def fresh(ticks, start, session, pos):
    """Two consecutive updates from this login after the action, even on a repeated tile."""
    if start < 0 or len(ticks) < start + 2:
        return False
    a, b = ticks[-2:]
    return (a[0] == b[0] == session and a[1] + 1 == b[1] and a[2:] == b[2:] == pos
            and (not start or ticks[start - 1][0] != session or a[1] > ticks[start - 1][1]))


def stable(sample, after, duration):
    if not sample:
        return False
    first, start = sample["first"]
    last, end = sample["last"]
    return (after < first < last and 0 <= start < end <= sample["at"]
            and end - start >= duration and sample["grid"] > 0)


def dwell(name):
    return POLICY["travelMs"] if name.startswith("travel-") else POLICY["stableMs"]


async def wait(page, game, name, *, click=None):
    record = page.record
    ticks = record["positionTicks"]
    pos, revision, _ = (EDIT | TRAVEL)[name]
    gate = dict(pos=pos, revision=revision, menu=click is not None)
    entry = record["waits"][name] = dict(gate, start=len(ticks))
    start = monotonic()
    try:
        if click is not None:
            entry["cut"] = await page.evaluate("""(() => {
                if (testWidgetsOverlay()?.menu) throw Error("Stale menu");
                return ev.length;
            })()""")
            entry["point"] = click
            await page.mouse(*click, "right")
        entry["after"] = await page.evaluate(f"(window.benchmarkGate={json.dumps(gate)},frameNumber)")
        # Only focus recovery has a separate allowance. The enclosing visit
        # deadline includes both the wait and any recovery.
        deadline = asyncio.get_running_loop().time() + POLICY["timeoutSeconds"]
        while True:
            pauses = record["focus"]["pauses"]
            count = len(pauses)
            await page.check_focus()
            if len(pauses) > count:
                deadline += pauses[-1]["elapsedMs"] / 1000
            if asyncio.get_running_loop().time() >= deadline:
                raise TimeoutError
            async with asyncio.timeout_at(deadline):
                sample = await page.evaluate(SAMPLE)
                player, = game._players.values()
                current = [player.cur_x, player.cur_z, player.cur_level]
                session = len(record["logins"])
                if name in ("walk", "retry-walk"):
                    check(not record.get("npcOptions") and len(record["walks"]) <= session,
                          "Unexpected outbound interaction")
                    if len(record["walks"]) < session:
                        sample = None
                    else:
                        check(record["walks"][-1][1:] == TILE[:2], "Wrong walk destination")
                if current == pos and stable(sample, entry["after"], dwell(name)) and (
                        click is not None or fresh(ticks, entry["start"], session, pos)):
                    entry.update(sample=sample, server=current, stop=len(ticks))
                    break
                await asyncio.sleep(POLICY["pollMs"] / 1000)
        await page.evaluate("window.benchmarkGate=undefined")
    except TimeoutError as exc:
        raise TimeoutError(f"Readiness timeout at {name}") from exc
    finally:
        entry["elapsedMs"] = round((monotonic() - start) * 1000, 1)


def verify(v):
    """Rebuild each gate against its own checkpoint, click and per-login tick range."""
    checks, ticks = v["checks"], v["positionTicks"]
    events = v["observed"]["events"]
    check(v["menus"][1][2], "Missing replacement pick point")
    plan = EDIT.copy()
    if not v["menus"][0][2]:  # 2732 may have no exposed point.
        del plan["target"]
    if v["workload"] == "journey":
        plan.update(TRAVEL)
    check(list(v["waits"]) == list(plan), "Missing or reordered readiness checks")
    previous = stop = grid = 0
    for name, (pos, revision, tag) in plan.items():
        row = v["waits"][name]
        sample = row["sample"]
        menu = name in ("target", "replacement", "walkMenu", "retry-walkMenu")
        duration = dwell(name)
        check(row["menu"] == menu and row["pos"] == row["server"] == pos
              and previous <= row["after"] and stable(sample, row["after"], duration)
              and row["revision"] == sample["revision"] == revision
              and sample["serial"] == checks[tag].get("serial") and sample["at"] <= checks[tag]["t"]
              and stop <= row["start"] <= row["stop"] <= len(ticks)
              and row["elapsedMs"] >= duration, f"Invalid readiness at {name}")

        if name.startswith("travel-"):
            check(sample["grid"] > grid, "Stale travel grid")
        grid = sample["grid"]
        if menu:
            if name.endswith("walkMenu"):
                point = (v["retry"] if name.startswith("retry-") else v)["walkPoint"]
            else:
                point = v["menus"][int(name == "replacement")][2]["point"]
            check(row["point"] == point and 0 <= row["cut"] < len(events), "Wrong click")
            consume = next(e for e in events[row["cut"]:] if e[1] == "consume")
            check(checks[tag].get("menu") and previous < consume[2] <= sample["first"][0]
                  and consume[3:7] == [sample["serial"], revision, *row["point"]],
                  f"Missing fresh menu at {name}")
        else:
            check(fresh(ticks[:row["stop"]], row["start"], 2 if name == "retry-walk" else 1, pos),
                  f"Missing fresh positions at {name}")
        previous, stop = sample["last"][0], row["stop"]
    return {name: row["elapsedMs"] for name, row in v["waits"].items()}
