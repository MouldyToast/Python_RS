"""
content/generic/locs/transitions.py — cross-area transition handlers.
                                       (v3 — full data)

Primary source: the Skretzo-derived transport data files —
loc_transitions.json (caves, boss entrances, Enter/Exit, Cross,
tunnels, Jump-to, …) and teleportation_levers.json.  Each (loc id,
menu action) key registers a keyed handler on every op slot whose
cache op text matches the action.

Fallback source: the discovered transition pairs from loc_pairs.py
(the old paired_transitions Enter/Exit set) — registered AFTER the
data handlers with subscribe_if_absent, so they only fill locs the
data files don't cover.  Delete the fallback block once you trust the
data coverage; nothing else depends on it.

All registration uses subscribe_if_absent, so boss-specific plugins
(content/bosses/ loads before content/generic/) keep priority —
kbd_instance still owns levers 1816/1817 exactly as before.

Requirement fields in the data (skills/items/quests on a few
entries) are NOT enforced yet — agility_shortcuts.json is not
registered at all until requirement gating exists.

Other concerns live elsewhere:
  Open/Close toggling → doors.py (TSPS catalog and loc-pair fallback)
  Climb-up/down ops   → ladders.py and the ClimbLinks placement resolver
"""

import logging

from content.skills.agility.agility import ALL_OBSTACLES as _AG_OBS

# Loc ids owned by the agility plugin.  Its obstacles register through
# the skill registry's verb tier, so an id-keyed claim here would
# shadow them (the ladders A2-fix failure mode) — and this file's data
# covers Cross / Enter / Jump-to, which ARE agility shortcut verbs.
_AGILITY_LOCS = frozenset(l for _ob in _AG_OBS for l in _ob.locs)

from engine.events.event_bus import PluginScript
from engine.game.movement import telejump
from content.generic.locs import transport_connections as tc
from content.generic.locs.loc_pairs import (
    get_pairs, find_partner_pos, TRANSITION_ONLY_OPS)

logger = logging.getLogger("rsprox.content.transitions")

# Climb ops are ladders.py territory even if a data file contains
# them; Open/Close are the door system's.
_SKIP_ACTIONS = {
    "climb-up", "climb-down", "climb", "go-up", "go-down",
    "crawl-up", "crawl-down", "descend", "ascend", "jump-down",
    "top-floor", "bottom-floor", "open", "close",
}

_DATA_FILES = ("loc_transitions.json", "teleportation_levers.json")


class TransitionScript(PluginScript):
    def startup(self, bus, server):
        loc_defs = server.entity_defs.locs

        # ── 1. data-driven handlers ──────────────────────────────
        registered = skipped_unknown = skipped_no_op = 0
        for filename in _DATA_FILES:
            table = tc.load(filename)
            for (oid, action), rule in table.items():
                if action in _SKIP_ACTIONS:
                    continue
                if oid in _AGILITY_LOCS:
                    continue        # agility obstacle — see header
                defn = loc_defs.get(oid)
                if defn is None:
                    skipped_unknown += 1
                    continue
                slots = [n for n in (1, 2, 3, 4, 5)
                         if (defn.ops.get(n, "") or "").lower() == action]
                if not slots:
                    skipped_no_op += 1
                    continue
                handler = _make_data_handler(oid, action, rule)
                for n in slots:
                    if bus.subscribe_if_absent(f"loc_op{n}", oid,
                                               handler):
                        registered += 1

        logger.info(
            f"TransitionScript: {registered} data handlers registered "
            f"({skipped_unknown} unknown loc ids, "
            f"{skipped_no_op} op-text mismatches skipped)")

        # ── 2. discovery fallback (gap coverage only) ────────────
        # Old paired_transitions behavior for locs the data files
        # don't know.  subscribe_if_absent → data handlers and boss
        # plugins always win.  Safe to delete this whole block once
        # data coverage is trusted.
        loc_angles = server.map_loader.loc_angles
        map_loader = server.map_loader
        fb = 0
        for loc_id, partner_id in get_pairs(server).transition_pairs.items():
            defn = loc_defs.get(loc_id)
            if defn is None:
                continue
            handler = None  # lazy
            if loc_id in _AGILITY_LOCS:
                continue            # agility obstacle — see header
            for op_num in (1, 2, 3):
                if defn.ops.get(op_num, "") not in TRANSITION_ONLY_OPS:
                    continue
                if handler is None:
                    handler = _make_pair_handler(loc_id, partner_id,
                                                 loc_angles, map_loader)
                if bus.subscribe_if_absent(f"loc_op{op_num}", loc_id,
                                           handler):
                    fb += 1
        logger.info(f"TransitionScript: {fb} discovery-fallback "
                    f"handlers registered")


# ── Handler factories ────────────────────────────────────────────

def _make_data_handler(oid, action, rule):
    """Telejump to the data-file destination for this (loc, action)."""
    def handler(session, info, **_):
        dest = tc.resolve(rule, session.cur_x, session.cur_z,
                          session.cur_level, info.get("x"),
                          info.get("z"))
        if dest is None:
            logger.warning(
                f"[{session.username}] Transition data: no origin row "
                f"matches player at ({session.cur_x},{session.cur_z},"
                f"{session.cur_level}) for loc {oid} '{action}'")
            return
        dx, dz, dlevel = dest
        telejump(session, dx, dz, dlevel)
        logger.info(
            f"[{session.username}] Transition [{rule.get('kind')}]: "
            f"loc {oid} '{action}' → ({dx},{dz}) level {dlevel}")
    return handler


def _make_pair_handler(loc_id, partner_id, loc_angles, map_loader):
    """Fallback: telejump to the discovered partner's world position
    (verbatim old paired_transitions behavior)."""
    def handler(session, info, **_):
        pos = find_partner_pos(loc_angles, partner_id,
                               info["x"], info["z"], map_loader)
        if pos is None:
            logger.warning(
                f"[{session.username}] Transition fallback: partner "
                f"loc {partner_id} not found in loaded map data "
                f"(source loc {loc_id} at ({info['x']},{info['z']}))")
            return
        dest_x, dest_z, dest_level = pos
        telejump(session, dest_x, dest_z, dest_level)
        logger.info(
            f"[{session.username}] Transition fallback: "
            f"loc {loc_id} → loc {partner_id} "
            f"({dest_x},{dest_z}) level {dest_level}")
    return handler