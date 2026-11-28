# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Infernal pyrelord."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [9465]
max_hit = 10                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magical melee'        # wiki
aggressive = False             # wiki
attributes = ['demon']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 124, "strength": 96, "defence": 68, "hitpoints": 184, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 18, "dslash": 18, "dcrush": 18, "dmagic": 0, "dlight": 18, "dstandard": 18, "dheavy": 18}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 1840.0, "category": 'Pyrefiends', "masters": ['mazchna', 'vannaka']}   # wiki
examine = 'A huge demonic being of fire.'   # wiki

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
            {"obj": "obj.mithril_axe", "weight": 4, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.mithril_full_helm", "weight": 4, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.staff_of_fire", "weight": 3, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.mithril_chainbody", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.adamant_med_helm", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.steel_armoured_boots", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.firerune", "weight": 21, "count": 50, "rolls": 3},   # wiki
            {"obj": "obj.firerune", "weight": 8, "count": 100, "rolls": 3},   # wiki
            {"obj": "obj.chaosrune", "weight": 5, "count": 20, "rolls": 3},   # wiki
            {"obj": "obj.deathrune", "weight": 3, "count": 5, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 10, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 24, "count": 60, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 20, "count": 200, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 400, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 600, "rolls": 3},   # wiki
            {"obj": "obj.gold_ore", "weight": 8, "count": 2, "rolls": 3},   # wiki
            {"obj": "obj.jug_wine", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"shared": "gem", "weight": 3},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_medium_sextant001", "num": 10, "den": 104, "clue": "medium"},   # wiki
    ],
}
