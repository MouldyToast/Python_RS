# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Tern."""
template = "melee"
npc_ids = [15228]
max_hit = 3                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'stab'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 25, "strength": 20, "defence": 0, "hitpoints": 22, "magic": 1, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 30, "dstandard": 30, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
examine = 'Down for what?'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 13237   # npc_tern_flying_attack_01
block_anim = 13236    # npc_tern_flying_idle_01 (idle fallback)
death_anim = 13238    # npc_tern_flying_death_01
death_anim_ticks = 4
attack_sounds = ['synth_8567']
extra_anims = {'npc_tern_flying_death_01_loop': 13239}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 500,
        "entries": [
            {"obj": "obj.flax_seed", "weight": 15, "count": 1},   # wiki
            {"obj": "obj.hemp_seed", "weight": 9, "count": 1},   # wiki
            {"obj": "obj.cotton_seed", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.coral_elkhorn_frag", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.coral_pillar_frag", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.coral_umbral_frag", "weight": 1, "count": 1},   # wiki
        ],
        "separate_rolls": [
            # {"num": 65, "den": 5000},  # VERIFY unresolved: wiki name 'Bird nest (seeds)'
            # {"num": 32, "den": 5000},  # VERIFY unresolved: wiki name 'Bird nest (ring)'
            # {"num": 1, "den": 5000},  # VERIFY unresolved: wiki name 'Bird nest (egg)#Red egg'
            # {"num": 1, "den": 5000},  # VERIFY unresolved: wiki name 'Bird nest (egg)#Green egg'
            # {"num": 1, "den": 5000},  # VERIFY unresolved: wiki name 'Bird nest (egg)#Blue egg'
            {"obj": "obj.feather", "num": 25, "den": 50, "count": "100..200"},   # wiki
            {"obj": "obj.raw_salmon", "num": 6, "den": 50},   # wiki
            {"obj": "obj.raw_tuna", "num": 4, "den": 50},   # wiki
            {"obj": "obj.sapphire", "num": 4, "den": 50},   # wiki
            {"obj": "obj.sapphire_ring", "num": 4, "den": 50},   # wiki
            {"obj": "obj.oak_roots", "num": 2, "den": 50},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.sailing_tern_feather", "num": 1, "den": 3},   # wiki
        {"obj": "obj.sailing_tern_beak", "num": 1, "den": 10},   # wiki
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 125, "clue": "easy"},   # wiki
    ],
}
