# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Chaos dwarf."""
template = "melee"
npc_ids = [291]
max_hit = 6                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 14                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 38, "strength": 42, "defence": 28, "hitpoints": 61, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 13, "strbns": 9, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 40, "dslash": 34, "dcrush": 25, "dmagic": 10, "dlight": 35, "dstandard": 35, "dheavy": 35}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 61.0, "category": 'Dwarves', "masters": ['turael', 'spria']}   # wiki
examine = 'A dwarf gone bad.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 99      # dwarf_attack
block_anim = 100      # dwarf_block
death_anim = 102      # dwarf_death
death_anim_ticks = 1
extra_anims = {'dwarf_stone_throw_launch': 922, 'dwarf_crossbow_attack': 7863}   # db — review for spec use

# drops VERIFY (scraper): main weights sum 133 > modal denominator 128; total widened
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 133,
        "entries": [
            {"obj": "obj.steel_full_helm", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.mithril_longsword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_sq_shield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.lawrune", "weight": 4, "count": 3},   # wiki
            {"obj": "obj.airrune", "weight": 3, "count": 24},   # wiki
            {"obj": "obj.chaosrune", "weight": 3, "count": 10},   # wiki
            {"obj": "obj.mindrune", "weight": 3, "count": 37},   # wiki
            {"obj": "obj.naturerune", "weight": 3, "count": 9},   # wiki
            {"obj": "obj.cosmicrune", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.deathrune", "weight": 1, "count": 3},   # wiki
            {"obj": "obj.waterrune", "weight": 1, "count": 10},   # wiki
            {"obj": "obj.coins", "weight": 40, "count": 92},   # wiki
            {"obj": "obj.coins", "weight": 18, "count": 47},   # wiki
            {"obj": "obj.coins", "weight": 11, "count": 25},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 150},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 350},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 15},   # wiki
            {"obj": "obj.coal", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.muddy_key", "weight": 7, "count": 1},   # wiki
            {"nothing": True, "weight": 5},   # wiki
            {"obj": "obj.cheese", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_bar", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.tomato", "weight": 1, "count": 1},   # wiki
            {"shared": "gem", "weight": 5},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
    ],
}
