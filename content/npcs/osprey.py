# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Osprey."""
template = "melee"
npc_ids = [15222]
max_hit = 6                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'stab'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 60, "strength": 50, "defence": 40, "hitpoints": 72, "magic": 1, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 30, "dstandard": 30, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
examine = 'A large and powerful bird of prey circling the oceans.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 13233   # npc_osprey_flying_attack_01
block_anim = 13232    # npc_osprey_flying_idle_01 (idle fallback)
death_anim = 13234    # npc_osprey_flying_death_01
death_anim_ticks = 4
attack_sounds = ['synth_8567']
extra_anims = {'npc_osprey_flying_death_01_loop': 13235}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 500,
        "entries": [
            {"obj": "obj.flax_seed", "weight": 20, "count": 1},   # wiki
            {"obj": "obj.hemp_seed", "weight": 12, "count": 1},   # wiki
            {"obj": "obj.cotton_seed", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.coral_elkhorn_frag", "weight": 12, "count": 1},   # wiki
            {"obj": "obj.coral_pillar_frag", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.coral_umbral_frag", "weight": 2, "count": 1},   # wiki
        ],
        "separate_rolls": [
            # {"num": 65, "den": 2500},  # VERIFY unresolved: wiki name 'Bird nest (seeds)'
            # {"num": 32, "den": 2500},  # VERIFY unresolved: wiki name 'Bird nest (ring)'
            # {"num": 1, "den": 2500},  # VERIFY unresolved: wiki name 'Bird nest (egg)#Red egg'
            # {"num": 1, "den": 2500},  # VERIFY unresolved: wiki name 'Bird nest (egg)#Green egg'
            # {"num": 1, "den": 2500},  # VERIFY unresolved: wiki name 'Bird nest (egg)#Blue egg'
            {"obj": "obj.feather", "num": 25, "den": 50, "count": "200..300"},   # wiki
            {"obj": "obj.raw_lobster", "num": 2, "den": 50},   # wiki
            {"obj": "obj.raw_tuna", "num": 5, "den": 50},   # wiki
            {"obj": "obj.emerald", "num": 4, "den": 50},   # wiki
            {"obj": "obj.emerald_ring", "num": 4, "den": 50},   # wiki
            {"obj": "obj.willow_roots", "num": 2, "den": 50},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.sailing_osprey_feather", "num": 1, "den": 3},   # wiki
        {"obj": "obj.sailing_osprey_beak", "num": 1, "den": 10},   # wiki
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 200, "clue": "medium"},   # wiki
    ],
}
