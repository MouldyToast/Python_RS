"""Weapon-specific special-attack animation overrides and sweep arcs."""

# ═══════════════════════════════════════════════════════════════════════
# Weapon animation overrides — variant weapons that share a spec type
# but use different anims/spotanims than the canonical weapon.
# Only fields that differ need to be listed.
# ═══════════════════════════════════════════════════════════════════════

WEAPON_ANIM_OVERRIDES: dict[int, dict] = {
    # Power of Death variants
    22296: {"seq_id": 7967, "player_spotanim_id": 1516},  # Staff of Light
    24144: {"seq_id": 3652, "player_spotanim_id": 1733},  # Staff of Balance
    # Crystal halberd (white sweep, not red)
    23987: {"target_spotanim_id": 1235},
    # Statius warhammer
    22622: {"player_spotanim_id": 844},
    # Crystal axe (Lumber Up)
    23673: {"player_spotanim_id": 1689},
    # Crystal harpoon (Fishstabber)
    23762: {"seq_id": 8333, "player_spotanim_id": 1688},
    # Infernal harpoon (Fishstabber)
    21031: {"seq_id": 7394, "player_spotanim_id": 246},
    # Blessed saradomin sword
    12808: {"seq_id": 1133},
    # Emberlight (Weaken)
    29589: {"player_spotanim_id": 2810},
}


# Dragon halberd "Sweep" arc — one spotanim per (colour, direction).
# Red north/south sit at 478/506, nowhere near the rest of the family.
_HALBERD_SWEEP = {
    "red":     {"north": 506,  "south": 478,  "east": 1172, "west": 1231},
    "white":   {"north": 1233, "south": 1232, "east": 1234, "west": 1235},
    "darkred": {"north": 1892, "south": 1891, "east": 1893, "west": 1894},
    "blue":    {"north": 1896, "south": 1895, "east": 1897, "west": 1898},
}

# Weapon -> arc colour. Anything unlisted falls back to red, which is the
# behaviour every halberd had before this change.
#   3204  dragon_halberd            red
#   23987 crystal_halberd           white  (was WEAPON_ANIM_OVERRIDES 1235)
#   24125 crystal_halberd_2500      white  (had no override — used red)
#   28049 bh_dragon_halberd_corrupted  UNVERIFIED, left on red. darkred
#         and blue exist and are unclaimed; if the corrupted halberd looks
#         wrong in game, "darkred" is the likely answer.
_HALBERD_COLOUR = {3204: "red", 23987: "white", 24125: "white"}


def _halberd_sweep_spotanim(session, npc, weapon_id):
    """Pick the sweep arc facing the tile actually being attacked.

    Uses the NPC's nearest occupied tile rather than its south-west
    origin, so a large NPC gets the arc on the side being struck.
    """
    colour = _HALBERD_COLOUR.get(weapon_id, "red")
    size = getattr(npc, "size", 1)
    nx = min(max(session.cur_x, npc.cur_x), npc.cur_x + size - 1)
    nz = min(max(session.cur_z, npc.cur_z), npc.cur_z + size - 1)
    dx = nx - session.cur_x
    dz = nz - session.cur_z
    if abs(dx) >= abs(dz):
        direction = "east" if dx >= 0 else "west"
    else:
        direction = "north" if dz >= 0 else "south"
    return _HALBERD_SWEEP[colour][direction]
