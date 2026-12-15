"""Import the pinned TSPS location travel data and audit it against cache 2796."""

import argparse
from collections import Counter, defaultdict
from contextlib import closing
from inspect import unwrap
import json
from pathlib import Path
import subprocess

from api.cache.cache_store import ArchiveIndex, CacheStore, read_group_files
from api.parsers.sym_resolve import load_sym_names
from config import DATA_DIR as PROJECT_DATA
from content.generic.locs import transport_connections
from content.skills.agility.agility import ALL_OBSTACLES
from content.world.loc_teleports import DATA_DIR, LocTeleports
from engine.map.map_loader import GameMapLoader, decode_locs
from engine.routefinder.collision_flags import BLOCK_WALK, GROUND_DECOR, LOC
from web.cache_transport import CACHE_ID, REVISION, validate_cache

TSPS_COMMIT = "d0aa2a861628479b101aed64be1f8954cf89e5f0"
TSPS_DATA = "server/plugins/world/data"
IMPORTS = {
    "loc-teleports.json": f"{TSPS_DATA}/loc-teleports.json",
    "loc-swaps.json": f"{TSPS_DATA}/loc-swaps.json",
    "TSPS-LICENSE.txt": "LICENSE",
}
LEGACY_TABLES = (
    "loc_transitions.json",
    "climb_connections.json",
    "teleportation_levers.json",
)
PLAYER_FLOOR_BLOCKED = BLOCK_WALK | GROUND_DECOR | LOC


def import_data(tsps, check):
    imported = {
        name: subprocess.check_output(
            ["git", "-C", str(tsps), "show", f"{TSPS_COMMIT}:{source}"]
        )
        for name, source in IMPORTS.items()
    }
    if check:
        for name, data in imported.items():
            target = DATA_DIR / name
            if not target.is_file() or target.read_bytes().replace(b"\r\n", b"\n") != data:
                raise ValueError(f"{target.name} differs from TSPS {TSPS_COMMIT}")
    else:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        for name, data in imported.items():
            (DATA_DIR / name).write_bytes(data)


def loc_states(base_id, loc_types, swaps):
    seen = {base_id}
    pending = [base_id]
    for loc_id in pending:
        multiloc = loc_types.get(loc_id, {}).get("multiloc") or {}
        related = {*multiloc.get("variants", ()), multiloc.get("fallback")}
        related.update(swaps.get(loc_id, ()))
        fresh = related - seen - {None}
        seen.update(fresh)
        pending.extend(fresh)
    return seen


def source_placement(target, ids, loc_types, swaps):
    """Find the TSPS ID among placed, transformed and opened states of the loc."""
    if target in ids:
        return "placed", [target]
    for kind, available_swaps in (("multiloc", {}), ("swap", swaps)):
        parents = [id_ for id_ in sorted(ids)
                   if target in loc_states(id_, loc_types, available_swaps)]
        if parents:
            return kind, parents
    return "missing", []


def packed_source_ids(cache, sources):
    """Read raw cache planes separately from Python_RS's logical map planes."""
    placements = defaultdict(set)
    index = ArchiveIndex.parse(cache, 5)
    squares = {(x >> 6, z >> 6) for x, z, _ in sources}
    for mx, mz in sorted(squares):
        group = (mx << 8) | mz
        if group not in index.group_file_ids:
            continue
        locs = read_group_files(cache, 5, index, group).get(1)
        if not locs:
            continue
        for loc_id, x, z, plane, _, _ in decode_locs(locs):
            position = ((mx << 6) + x, (mz << 6) + z, plane)
            if position in sources:
                placements[position].add(loc_id)
    return placements


def route_tiles(entry):
    """TSPS coordinates already have Python_RS's x, north/south, plane order."""
    if "to" in entry:
        yield "destination", tuple(entry["to"])
    else:
        for side in entry.get("sides", ()):
            yield "side_start", tuple(side["from"])
            yield "destination", tuple(side["to"])
    if "approach" in entry:
        yield "approach", tuple(entry["approach"])


def tile_status(tile, collision):
    if not collision.is_zone_allocated(*tile):
        return "no_collision_zone"
    if collision.get(*tile) & PLAYER_FLOOR_BLOCKED:
        return "blocked_floor"
    return "clear_floor"


def asset_references(entry):
    for field in ("anim", "sound"):
        if field in entry:
            yield field, entry[field]
    for req in entry.get("requires", ()):
        for field in ("varbit", "quest", "questStarted", "item", "tied"):
            if field in req:
                yield field, req[field]
        for outfit in req.get("wornAny", ()):
            for item in outfit:
                yield "item", item
        if "npc" in req.get("refuse", {}):
            yield "npc", req["refuse"]["npc"]
    for field in ("warn", "toggle"):
        if field in entry:
            yield "varbit", entry[field]["varbit"]
    for line in entry.get("warn", {}).get("dialogue", ()):
        if "npc" in line:
            yield "npc", line["npc"]
        if "expression" in line:
            yield "anim", line["expression"]


def revision_assets(cache, sound_ids):
    config = ArchiveIndex.parse(cache, 2)
    seqs = set(read_group_files(cache, 2, config, 12))
    npcs = set(read_group_files(cache, 2, config, 9))
    items = set(read_group_files(cache, 2, config, 10))
    varbits = set(read_group_files(cache, 2, config, 14))
    dumps = PROJECT_DATA / "osrs-dumps"
    varbit_names = load_sym_names(dumps, "varbit.sym")
    quest_rows = read_group_files(cache, 2, config, 38)
    named_quests = load_sym_names(dumps, "dbrow.sym")
    quests = {name.removeprefix("quest_") for name, row in named_quests.items()
              if name.startswith("quest_") and row in quest_rows}
    return {
        "anim": seqs,
        "sound": {id_ for id_ in sound_ids if cache.read_group(4, id_)},
        "varbit": varbits | {name for name, id_ in varbit_names.items() if id_ in varbits},
        "quest": quests,
        "questStarted": quests,
        "item": items,
        "tied": items,
        "npc": npcs,
    }


def registered_handlers(bus, op, option, loc_ids):
    """Inspect the booted bus for audit evidence without firing content actions."""
    handlers = []
    for loc_id in sorted(loc_ids):
        handler = bus._keyed.get((f"loc_op{op}", loc_id))
        if handler is not None:
            handlers.append({"id": loc_id, "module": unwrap(handler).__module__})
        fallback = bus._keyed.get((f"loc_op{op}_fallback", loc_id))
        if fallback is not None:
            handlers.append({"id": loc_id, "module": unwrap(fallback).__module__, "fallback": True})
    generic = bus._keyed.get((f"loc_op{op}_text", hash(option.lower())))
    if generic is not None:
        handlers.append({"option": option, "module": unwrap(generic).__module__})
    return handlers


def boot_audit_server(cache):
    from tempfile import TemporaryDirectory
    from unittest.mock import patch

    from content.grand_exchange import ge_price_manager
    from game_server import GameServer

    # Boot can refresh the saved GE price timestamp. Keep that write outside the checkout.
    with TemporaryDirectory() as temp, patch.object(
            ge_price_manager, "PRICE_FILE", str(Path(temp) / "ge_prices.json")):
        return GameServer(cache)


def audit(cache, entries, swap_data, server=None):
    entries = tuple(entries)
    maps = server.map_loader if server else GameMapLoader(cache)
    loc_types = maps._ensure_loc_types()
    sources = {(row["x"], row["y"], row["z"]) for row in entries}
    packed = packed_source_ids(cache, sources)
    tiles = sources | {tile for row in entries for _, tile in route_tiles(row)}
    for mx, mz in sorted({(x >> 6, z >> 6) for x, z, _ in tiles}):
        maps.load_square(mx, mz)
    placed = defaultdict(set)
    for x, z, plane, loc_id in maps.loc_angles:
        position = (x, z, plane)
        if position in sources:
            placed[position].add(loc_id)
    swaps = defaultdict(set)
    for row in swap_data["swaps"]:
        if "becomes" in row:
            swaps[row["id"]].add(row["becomes"])
    assets = revision_assets(cache, {row["sound"] for row in entries if "sound" in row})
    legacy = {name: transport_connections.load(name) for name in LEGACY_TABLES}
    agility_ids = {loc for obstacle in ALL_OBSTACLES for loc in obstacle.locs}
    results = []
    for row in entries:
        loc_id = row["id"]
        position = (row["x"], row["y"], row["z"])
        source, parents = source_placement(loc_id, placed[position], loc_types, swaps)
        option = row["option"].casefold()
        active_option = loc_types.get(loc_id, {}).get("ops", {}).get(row["op"])
        option_ids = {
            id_ for id_ in loc_states(loc_id, loc_types, {})
            if loc_types.get(id_, {}).get("ops", {}).get(row["op"], "").casefold() == option
        }
        candidates = {loc_id, *parents, *option_ids}
        route = [
            {"role": role, "tile": tile, "collision": tile_status(tile, maps.collision)}
            for role, tile in route_tiles(row)
        ]
        missing_refs = [
            [field, value] for field, value in dict.fromkeys(asset_references(row))
            if (value.replace("_", "") if field in ("quest", "questStarted") else value)
            not in assets[field]
        ]
        runtime = sorted(row.keys() & {
            "anim", "approach", "ask", "fade", "mesbox", "message", "messages", "requires",
            "sides", "sound", "toggle", "warn", "warningScreen",
        })
        blockers = []
        if source == "missing":
            blockers.append("source_placement")
        if not option_ids:
            blockers.append("active_option")
        if any(tile["collision"] != "clear_floor" for tile in route):
            blockers.append("route_collision")
        if missing_refs:
            blockers.append("asset_references")
        result = {
            "name": row["name"],
            "id": loc_id,
            "placement": position,
            "op": row["op"],
            "option": row["option"],
            "source": source,
            "placed_ids": parents,
            "packed_exact_placement": loc_id in packed[position],
            "cache_option": active_option,
            "matching_option_ids": sorted(option_ids),
            "tiles": route,
            "missing_refs": missing_refs,
            "legacy_lookup": [
                name for name, rules in legacy.items() if any((id_, option) in rules for id_ in candidates)
            ],
            "agility_owner": bool(candidates & agility_ids),
            "runtime_features": runtime,
            "cache_review": blockers,
        }
        if "source" in row:
            result["upstream_source_note"] = row["source"]
        if "recordings" in row:
            result["recordings"] = row["recordings"]
        if server is not None:
            result["registered_handlers"] = registered_handlers(server.bus, row["op"], option, candidates)
            skill_registry = server.skill_registry
            result["registered_skill_locs"] = sorted(
                id_ for id_ in candidates
                if skill_registry.node("loc", id_) is not None or skill_registry.is_inert("loc", id_)
            )
        results.append(result)
    return {
        "revision": REVISION,
        "cache": CACHE_ID,
        "tsps_commit": TSPS_COMMIT,
        "entries": len(results),
        "source_placements": dict(Counter(row["source"] for row in results)),
        "direct_packed_matches": sum(row["packed_exact_placement"]
                                     and row["id"] in row["matching_option_ids"] for row in results),
        "cache_review": dict(Counter(issue for row in results for issue in row["cache_review"])),
        "without_cache_review": sum(not row["cache_review"] for row in results),
        "rows": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tsps", type=Path, default=PROJECT_DATA.parents[1] / "tsps")
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--check", action="store_true", help="Compare the vendored files with TSPS")
    parser.add_argument("--owners", action="store_true", help="Include handlers from a booted GameServer")
    parser.add_argument("--report", type=Path, help="Write one audit result per catalog entry")
    args = parser.parse_args()
    with closing(CacheStore(args.cache)) as cache:
        validate_cache(cache)
        import_data(args.tsps, args.check)
        swaps = json.loads((DATA_DIR / "loc-swaps.json").read_text(encoding="utf-8"))
        server = boot_audit_server(cache) if args.owners else None
        report = audit(cache, LocTeleports(), swaps, server)
    if args.report:
        args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "rows"}, indent=2))


if __name__ == "__main__":
    main()
