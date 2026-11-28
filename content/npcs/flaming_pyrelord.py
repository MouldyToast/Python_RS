# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Flaming pyrelord."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [7394]
max_hit = 7                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magical melee'        # wiki
aggressive = False             # wiki
attributes = ['demon']                # wiki
elemental_weakness = ("water", 100)   # wiki
stats = {"attack": 98, "strength": 65, "defence": 52, "hitpoints": 125, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 18, "dslash": 18, "dcrush": 18, "dmagic": 0, "dlight": 18, "dstandard": 18, "dheavy": 18}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 1250.0, "category": 'Pyrefiends', "masters": ['mazchna', 'vannaka']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A large demonic being of fire.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1582    # pyrefiend_attack
block_anim = 1581     # pyrefiend_defend
death_anim = 1580     # pyrefiend_death
death_anim_ticks = 2

drops = {
    "always": [
        {"obj": "obj.fiendish_ashes"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.steel_axe", "weight": 4, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.steel_full_helm", "weight": 4, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.staff_of_fire", "weight": 3, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.mithril_chainbody", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.adamant_med_helm", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.steel_armoured_boots", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.firerune", "weight": 21, "count": 30, "rolls": 3},   # wiki
            {"obj": "obj.firerune", "weight": 8, "count": 60, "rolls": 3},   # wiki
            {"obj": "obj.chaosrune", "weight": 5, "count": 12, "rolls": 3},   # wiki
            {"obj": "obj.deathrune", "weight": 3, "count": 3, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 10, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 24, "count": 40, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 20, "count": 120, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 200, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 450, "rolls": 3},   # wiki
            {"obj": "obj.gold_ore", "weight": 8, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.jug_wine", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"shared": "gem", "weight": 3},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.trail_clue_medium_sextant001", "num": 10, "den": 128, "clue": "medium"},   # wiki
    ],
}
