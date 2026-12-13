"""Superior Garden room — furniture definitions, hotspot spaces, and
object interactions.

Pool drink handler ported from Zenyte superiorgarden/Pool.java.
Zenyte bug fix: Pool.java used loc 29122 (the unbuilt hotspot) for both
tier 1 and tier 3 — the correct loc IDs are 29238 (revitalisation) and
29240 (fancy rejuvenation).  Pool tiers verified against loc.sym:
  29237  poh_pool_restoration       → tier 0: spec only
  29238  poh_pool_revitalisation    → tier 1: + run energy
  29239  poh_pool_rejuvenation      → tier 2: + prayer
  29240  poh_pool_recovery          → tier 3: + all stats to base
  29241  poh_pool_regeneration      → tier 4: + full HP
All five have op1=Drink in dump.loc.
"""

from api.config import refs

FURNITURE_SUPERIOR_GARDEN = {
    "SPIRIT_TREE": dict(lvl=75, xp=700, locs=(29227,), item=20635, row=5970, mats=((5375, 1),), ticks=1, reqs=(('farming', 83),)),  # poh_superior_garden_teleport_tree
    "OBELISK": dict(lvl=80, xp=3000, locs=(31554,), item=21788, row=5973, mats=((21804, 4), (8786, 4)), ticks=2),  # poh_superior_garden_wilderness_obelisk
    "FAIRY_RING": dict(lvl=85, xp=535, locs=(29228,), item=20636, row=5971, mats=((6004, 10), (20609, 1)), ticks=3),  # poh_superior_garden_teleport_ring
    "SPIRIT_TREE_AND_FAIRY_RING": dict(lvl=95, xp=1170, locs=(29229,), item=20637, row=5972, mats=((5375, 1), (6004, 10), (20609, 1)), ticks=4, reqs=(('farming', 83),)),  # poh_spirit_ring
    "TOPIARY_BUSH": dict(lvl=65, xp=141, locs=(29230,), item=20638, row=5976, mats=((8443, 1),), ticks=1),  # poh_superior_garden_topiary
    "RESTORATION_POOL": dict(lvl=65, xp=706, locs=(29237,), item=20639, row=5977, mats=((3420, 5), (1929, 5), (566, 1000), (559, 1000)), ticks=10),  # poh_superior_garden_pool_restoration
    "REVITALISATION_POOL": dict(lvl=70, xp=850, locs=(29238,), item=20640, row=5978, mats=((12625, 10),), ticks=3, upg=True),  # poh_superior_garden_pool_revitalisation
    "REJUVENATION_POOL": dict(lvl=80, xp=900, locs=(29239,), item=20641, row=5979, mats=((2434, 10),), ticks=3, upg=True),  # poh_superior_garden_pool_rejuvenation
    "FANCY_REJUVENATION_POOL": dict(lvl=85, xp=1950, locs=(29240,), item=20642, row=5980, mats=((3024, 10), (8786, 2)), ticks=4, upg=True),  # poh_superior_garden_pool_recovery
    "ORNATE_REJUVENATION_POOL": dict(lvl=90, xp=3107, locs=(29241,), item=20643, row=5981, mats=((12905, 10), (8784, 5), (565, 1000)), ticks=10, upg=True),  # poh_superior_garden_pool_regeneration
    "ZEN_THEME": dict(lvl=65, xp=297, locs=(29246, 29245, 29244, 29242, 29242, 29242, 29243, 29247), item=20644, row=5982, mats=((1783, 6), (6955, 1), (8419, 1)), ticks=2),  # poh_superior_garden_theme_zen
    "OTHERWORDLY_THEME": dict(lvl=75, xp=316, locs=(29252, 29251, 29250, 29248, 29248, 29248, 29249, 29253), item=20645, row=5983, mats=((6034, 8), (1767, 1), (6004, 4), (7409, 1)), ticks=4),  # poh_superior_garden_theme_zanaris
    "VOLCANIC_THEME": dict(lvl=85, xp=4464, locs=(29260, 29259, 29258, 29257, 29256, 29255, 29254, 29261), item=20646, row=5984, mats=((6983, 2), (6573, 6), (554, 1000), (4699, 2000)), ticks=10),  # poh_superior_garden_theme_tzhaar
    "REDWOOD_FENCE": dict(lvl=75, xp=240, locs=(29262, 29263, 29264), item=20647, row=5985, mats=((19669, 10), (2353, 2)), ticks=4),  # poh_superior_garden_redwood_fence
    "OBSIDIAN_FENCE": dict(lvl=83, xp=2741, locs=(29267, 29268, 29269), item=20648, row=5986, mats=((6526, 10), (6528, 2), (6522, 25)), ticks=10),  # poh_superior_garden_obsidian_fence
    "TEAK_GARDEN_BENCH": dict(lvl=66, xp=540, locs=(29270, 29271), item=20649, row=5987, mats=((8780, 6),), ticks=6),  # poh_superior_garden_bench_teak
    "GNOME_BENCH": dict(lvl=77, xp=840, locs=(29272, 29273), item=20650, row=5988, mats=((8782, 6),), ticks=6),  # poh_superior_garden_bench_mahogany
    "MARBLE_DECORATIVE_BENCH": dict(lvl=88, xp=3000, locs=(29274, 29275), item=20651, row=5989, mats=((8786, 6),), ticks=2),  # poh_superior_garden_bench_marble
    "OBSIDIAN_DECORATIVE_BENCH": dict(lvl=98, xp=2331, locs=(29276, 29277), item=20652, row=5990, mats=((8786, 3), (6573, 1), (554, 250), (4699, 500)), ticks=10),  # poh_superior_garden_bench_obsidian
}

SPACES_SUPERIOR_GARDEN = {
    "TELEPORT_SPACE": ((29120,),
        ("SPIRIT_TREE", "OBELISK", "FAIRY_RING", "SPIRIT_TREE_AND_FAIRY_RING")),  # poh_superior_garden_hotspot_treering
    "TOPIARY_SPACE": ((29121,),
        ("TOPIARY_BUSH",)),  # poh_superior_garden_hotspot_topiary
    "POOL_SPACE": ((29122,),
        ("RESTORATION_POOL", "REVITALISATION_POOL", "REJUVENATION_POOL", "FANCY_REJUVENATION_POOL", "ORNATE_REJUVENATION_POOL")),  # poh_superior_garden_hotspot_pool
    "THEME_SPACE": ((29123, 29124, 29125, 29126, 29127, 29128, 29129, 29130),
        ("ZEN_THEME", "OTHERWORDLY_THEME", "VOLCANIC_THEME")),  # poh_superior_garden_hotspot_theme_outercorner
    "FENCING_SPACE": ((29131, 29132, 29133),
        ("REDWOOD_FENCE", "MARBLE_WALL", "OBSIDIAN_FENCE")),  # poh_superior_garden_hotspot_fence_middle
    "SUPERIOR_SEATING_SPACE": ((29138, 29139),
        ("TEAK_GARDEN_BENCH", "GNOME_BENCH", "MARBLE_DECORATIVE_BENCH", "OBSIDIAN_DECORATIVE_BENCH")),  # poh_superior_garden_hotspot_seating_b_left
    "SUPERIOR_SEATING_SPACE2": ((29136, 29137),
        ("TEAK_GARDEN_BENCH", "GNOME_BENCH", "MARBLE_DECORATIVE_BENCH", "OBSIDIAN_DECORATIVE_BENCH")),  # poh_superior_garden_hotspot_seating_a_left
}


# ────────────────────────────────────────────────────────────────────
# Object interactions
# ────────────────────────────────────────────────────────────────────

# Pool loc id -> tier.  Tier determines which stats are restored.
_POOL_TIER = {
    29237: 0,   # restoration       — spec only
    29238: 1,   # revitalisation    — + run energy
    29239: 2,   # rejuvenation      — + prayer
    29240: 3,   # fancy rejuvenation — + all stats to base
    29241: 4,   # ornate rejuvenation — + full HP
}


def _pool_drink(session, info=None, **_):
    """Op1 (Drink) on any pool tier.  Zenyte Pool.java drink()."""
    if info is None:
        return
    tier = _POOL_TIER.get(info["id"])
    if tier is None:
        return

    from api.player_output.ui_api import mes
    from api.stats.stats import (
        STAT_HITPOINTS, STAT_PRAYER, NUM_STATS, xp_for_level, _send_stat,
    )
    from content.consumables.consumables import _set_cur, _base_level
    from content.consumables.consumables import _set_run_energy

    # Tier 0+: restore special attack energy (varp 300, 1000 = 100%)
    session.varps.set_varp(refs.varps.sa_energy, 1000)

    # Tier 1+: restore run energy to 100%
    if tier >= 1:
        _set_run_energy(session, 100.0)

    # Tier 2+: restore prayer to base level
    if tier >= 2:
        base = _base_level(session, STAT_PRAYER)
        cur = session.stats[STAT_PRAYER][0]
        if cur < base:
            _set_cur(session, STAT_PRAYER, base)

    # Tier 3+: restore all stats (except HP and Prayer) to base
    if tier >= 3:
        for stat in range(NUM_STATS):
            if stat == STAT_HITPOINTS or stat == STAT_PRAYER:
                continue
            cur = session.stats[stat][0]
            base = _base_level(session, stat)
            if cur < base:
                _set_cur(session, stat, base)

    # Tier 4: restore hitpoints to max
    if tier >= 4:
        if session.hp < session.max_hp:
            _set_cur(session, STAT_HITPOINTS, session.max_hp)

    mes(session, "You feel replenished.")


def register_interactions(bus):
    """Wire object interaction handlers for the Superior Garden room.

    Called by ConstructionPlugin.startup() — one call per room that
    has interactions.
    """
    from api.script.script_dsl import on_op_loc

    for loc_id in _POOL_TIER:
        on_op_loc(bus, 1, loc_id, _pool_drink)