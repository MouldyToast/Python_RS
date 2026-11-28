# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Pyrelord."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [6762, 6795]
max_hit = 5                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magical melee'        # wiki
respawn = 15                   # wiki
aggressive = False             # wiki
attributes = ['demon']                # wiki
elemental_weakness = ("water", 100)   # wiki
stats = {"attack": 60, "strength": 40, "defence": 30, "hitpoints": 80, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 10, "dslash": 10, "dcrush": 10, "dmagic": 0, "dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 80.0, "category": 'Pyrefiends', "masters": ['mazchna', 'vannaka']}   # wiki
examine = 'A large fire demon.'   # wiki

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
            {"obj": "obj.mithril_axe", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.mithril_full_helm", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.staff_of_fire", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mithril_chainbody", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_med_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.steel_armoured_boots", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.firerune", "weight": 21, "count": 50},   # wiki
            {"obj": "obj.firerune", "weight": 8, "count": 100},   # wiki
            {"obj": "obj.chaosrune", "weight": 5, "count": 20},   # wiki
            {"obj": "obj.deathrune", "weight": 3, "count": 5},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 10},   # wiki
            {"obj": "obj.coins", "weight": 24, "count": 60},   # wiki
            {"obj": "obj.coins", "weight": 20, "count": 200},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 400},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 600},   # wiki
            {"obj": "obj.gold_ore", "weight": 8, "count": 2},   # wiki
            {"obj": "obj.jug_wine", "weight": 2, "count": 1},   # wiki
            {"shared": "gem", "weight": 3},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 104, "clue": "medium"},   # wiki
    ],
}
