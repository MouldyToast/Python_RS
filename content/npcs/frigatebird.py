# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Frigatebird."""
template = "melee"
npc_ids = [15226]
max_hit = 8                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'stab'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 80, "strength": 70, "defence": 40, "hitpoints": 79, "magic": 1, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 30, "dstandard": 30, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
examine = 'A magnificent sea bird, effortlessly soaring in the sky.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 13241   # npc_frigatebird_flying_attack_01
block_anim = 13240    # npc_frigatebird_flying_idle_01 (idle fallback)
death_anim = 13242    # npc_frigatebird_flying_death_01
death_anim_ticks = 4
extra_anims = {'npc_frigatebird_flying_death_01_loop': 13243}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 500,
        "entries": [
            {"obj": "obj.flax_seed", "weight": 30, "count": 1},   # wiki
            {"obj": "obj.hemp_seed", "weight": 18, "count": 1},   # wiki
            {"obj": "obj.cotton_seed", "weight": 12, "count": 1},   # wiki
            {"obj": "obj.coral_elkhorn_frag", "weight": 18, "count": 1},   # wiki
            {"obj": "obj.coral_pillar_frag", "weight": 9, "count": 1},   # wiki
            {"obj": "obj.coral_umbral_frag", "weight": 3, "count": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.feather", "num": 18, "den": 50, "count": "300..500"},   # wiki
            {"obj": "obj.raw_swordfish", "num": 5, "den": 50},   # wiki
            {"obj": "obj.raw_lobster", "num": 2, "den": 50},   # wiki
            {"obj": "obj.ruby", "num": 5, "den": 50},   # wiki
            {"obj": "obj.ruby_ring", "num": 5, "den": 50},   # wiki
            {"obj": "obj.maple_roots", "num": 2, "den": 50},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.sailing_frigatebird_feather", "num": 1, "den": 3},   # wiki
        {"obj": "obj.sailing_frigatebird_beak", "num": 1, "den": 10},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 170, "clue": "hard"},   # wiki
    ],
}
