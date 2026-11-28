# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Hobgoblin."""
template = "melee"
npc_ids = [3050]
max_hit = 5                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 33, "strength": 31, "defence": 36, "hitpoints": 49, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 8, "strbns": 10, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 1, "dslash": 1, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 49.0, "category": 'Hobgoblins', "masters": ['mazchna', 'vannaka']}   # wiki
examine = 'An ugly, smelly creature, with a spear.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 163     # hobgoblin_attack
block_anim = 165      # hobgoblin_block
death_anim = 167      # hobgoblin_death
death_anim_ticks = 1
extra_anims = {'hobgoblin_attackunarmed': 164, 'hobgoblin_spear_attack': 4784}   # db — review for spec use

# drops VERIFY (scraper): main weights sum 132 > modal denominator 128; total widened
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 132,
        "entries": [
            {"obj": "obj.iron_sword", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.steel_dagger", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.steel_longsword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.lawrune", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.waterrune", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.firerune", "weight": 2, "count": 7},   # wiki
            {"obj": "obj.bodyrune", "weight": 2, "count": 6},   # wiki
            {"obj": "obj.chaosrune", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.naturerune", "weight": 2, "count": 4},   # wiki
            {"obj": "obj.cosmicrune", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.iron_javelin", "weight": 1, "count": 5},   # wiki
            {"obj": "obj.coins", "weight": 34, "count": 15},   # wiki
            {"obj": "obj.coins", "weight": 24, "count": 5},   # wiki
            {"obj": "obj.coins", "weight": 4, "count": 28},   # wiki
            {"obj": "obj.coins", "weight": 4, "count": 62},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 42},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.limpwurt_root", "weight": 21, "count": 1},   # wiki
            {"obj": "obj.goblin_armour", "weight": 5, "count": 1},   # wiki
            {"nothing": True, "weight": 2},   # wiki
            {"shared": "herb", "weight": 7},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.champions_challenge_hobgoblin", "num": 1, "den": 5000},   # wiki
    ],
}
