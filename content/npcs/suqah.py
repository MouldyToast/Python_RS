# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Suqah."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [787, 788, 789, 790, 791, 792, 793]
max_hit = 10                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'stab, magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 20)   # wiki
stats = {"attack": 95, "strength": 95, "defence": 95, "hitpoints": 105, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 50, "dslash": 70, "dcrush": 70, "dmagic": 90, "dlight": 50, "dstandard": 30, "dheavy": 50}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 107.6, "category": 'Suqahs', "masters": ['nieve', 'duradel']}   # wiki
xp_bonus = 2.5   # wiki
examine = 'A strange creature unique to Lunar Isle.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4387    # suqka_attack
block_anim = 4384     # suqka_defend
death_anim = 4389     # suqka_death
death_anim_ticks = 3
extra_anims = {'suqka_defend_swords': 4385, 'suqka_attack_swords': 4388}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
        {"obj": "obj.suqka_hide_untanned"},   # wiki  VERIFY: cache param_46=big_bones
    ],
    "pre_roll": [
        {"obj": "obj.lunar_tiara", "num": 1, "den": 2},   # wiki
    ],
    "main": {
        "total": 129,
        "entries": [
            {"obj": "obj.suqka_tooth", "weight": 69, "count": 1},   # wiki
            {"obj": "obj.unidentified_guam", "weight": 30, "count": 1},   # wiki
            {"obj": "obj.unidentified_marentill", "weight": 25, "count": 1},   # wiki
            {"shared": "gem", "weight": 5},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 129, "clue": "hard"},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
