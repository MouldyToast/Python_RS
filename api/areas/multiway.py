"""
Unified multiway (multi-combat) check — api/areas/multiway.py

THE place combat code asks "is this actor in multi?".  Combines the
two layers without either knowing about the other:

  * instance space (x >= 6400)  ->  the instance's per-spec multiway
    flag (api/instances/instance_manager.in_multiway — unchanged)
  * static world                ->  the polygon area index built from
    rsmod's multiway.json (engine/game/multiway_areas.py)

rsmod equivalents:
    Player.mapMultiway(areaChecker)   api/player/.../PlayerExtensions.kt:90
    Npc.mapMultiway(areaChecker)      api/npc/.../NpcExtensions.kt:34
    MultiwayAreaScript.kt             varbit 4605 enter/exit indicator

Callers (post-patch):
    combat_pvn.py       player-side single-combat gates (x2)
    combat_nvp.py       npc-side single-combat gate (npc coords —
                        rsmod NvPCombatScript checks the NPC, not the
                        player)
    ancient_spells.py   burst/barrage AoE spread gate
    player_main_process per-tick indicator update
"""

import logging

logger = logging.getLogger("rsprox.multiway")

# The crossed-swords multi-combat icon.  rsmod .data/symbols/varbit.sym:
#   4605  multiway_indicator
# Client cs2 reacts to the varbit update — the varp/bit mapping comes
# from the cache via VarbitStore, nothing to hardcode here.
MULTIWAY_INDICATOR_VARBIT = 4605


def in_multiway(session):
    """True when the PLAYER stands in a multiway area.

    rsmod Player.mapMultiway — consulted by the player-side
    single-combat gates and the AoE spread rule."""
    from api.instances.instance_region import in_instance_area
    if in_instance_area(session.cur_x):
        from api.instances.instance_manager import \
            in_multiway as _inst_multiway
        return _inst_multiway(session)
    from engine.game.multiway_areas import in_multiway_area
    return in_multiway_area(session.cur_x, session.cur_z,
                            session.cur_level)


def npc_in_multiway(npc, session):
    """True when the NPC stands in a multiway area.

    rsmod Npc.mapMultiway — the NvP gate checks the NPC's own coords,
    not the player's (they can differ on a boundary tile).  Instanced
    NPCs (x >= 6400) fall back to the attacked player's instance flag:
    both actors share the instance, and the region manager has no
    npc -> session reverse lookup worth adding for this."""
    from api.instances.instance_region import in_instance_area
    if in_instance_area(npc.cur_x):
        from api.instances.instance_manager import \
            in_multiway as _inst_multiway
        return _inst_multiway(session)
    from engine.game.multiway_areas import in_multiway_area
    return in_multiway_area(npc.cur_x, npc.cur_z, npc.level)


def update_multiway_indicator(session):
    """Per-tick enter/exit diff -> varbit 4605 (rsmod
    MultiwayAreaScript onArea/onAreaExit, collapsed to a coord check
    since our lookup is a dict hit, not an area-queue dispatch).

    Runs in PlayerMainProcess after movement, so cur_x/cur_z are this
    tick's final coords.  Only touches the wire on state CHANGE; the
    set_varbit + immediate flush pattern matches music_plugin."""
    active = in_multiway(session)
    prev = getattr(session, "multiway_active", None)
    if active == prev:
        return
    session.multiway_active = active
    session.varps.set_varbit(MULTIWAY_INDICATOR_VARBIT,
                             1 if active else 0)
    from api.player_output.output import _flush_varps
    _flush_varps(session)
    logger.info(f"[{session.username}] multiway "
                f"{'enter' if active else 'exit'} at "
                f"({session.cur_x},{session.cur_z},"
                f"{session.cur_level})")