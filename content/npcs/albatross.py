# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Albatross."""
template = "melee"
npc_ids = [15224]
max_hit = 10                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'stab'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 100, "strength": 90, "defence": 60, "hitpoints": 135, "magic": 1, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 20, "dstandard": 25, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
examine = 'Albatross!'   # wiki

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "pre_roll": [
        {"obj": "obj.swift_albatross_feather", "num": 1, "den": 35},   # wiki
    ],
    "main": {
        "total": 500,
        "entries": [
            {"obj": "obj.flax_seed", "weight": 40, "count": 1},   # wiki
            {"obj": "obj.hemp_seed", "weight": 24, "count": 1},   # wiki
            {"obj": "obj.cotton_seed", "weight": 16, "count": 1},   # wiki
            {"obj": "obj.coral_elkhorn_frag", "weight": 24, "count": 1},   # wiki
            {"obj": "obj.coral_pillar_frag", "weight": 12, "count": 1},   # wiki
            {"obj": "obj.coral_umbral_frag", "weight": 4, "count": 1},   # wiki
        ],
        "separate_rolls": [
            # {"num": 65, "den": 1000},  # VERIFY unresolved: wiki name 'Bird nest (seeds)'
            # {"num": 32, "den": 1000},  # VERIFY unresolved: wiki name 'Bird nest (ring)'
            # {"num": 1, "den": 1000},  # VERIFY unresolved: wiki name 'Bird nest (egg)#Red egg'
            # {"num": 1, "den": 1000},  # VERIFY unresolved: wiki name 'Bird nest (egg)#Green egg'
            # {"num": 1, "den": 1000},  # VERIFY unresolved: wiki name 'Bird nest (egg)#Blue egg'
            {"obj": "obj.feather", "num": 14, "den": 50, "count": "500..1000"},   # wiki
            {"obj": "obj.raw_swordfish", "num": 5, "den": 50},   # wiki
            {"obj": "obj.raw_shark", "num": 2, "den": 50},   # wiki
            {"obj": "obj.diamond", "num": 5, "den": 50},   # wiki
            {"obj": "obj.diamond_ring", "num": 5, "den": 50},   # wiki
            {"obj": "obj.yew_roots", "num": 2, "den": 50},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.sailing_albatross_feather", "num": 1, "den": 2},   # wiki
        {"obj": "obj.sailing_albatross_beak", "num": 1, "den": 10},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 120, "clue": "hard"},   # wiki
    ],
}
