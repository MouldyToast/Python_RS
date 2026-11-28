# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ghast."""
template = "melee"
npc_ids = [5625]
max_hit = 4                    # wiki
attack_rate = 8                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 25)   # wiki
stats = {"attack": 80, "strength": 30, "defence": 60, "hitpoints": 115, "magic": 30, "ranged": 30}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100}   # wiki
examine = 'Aaargh... a Ghast!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1087    # ghast_attack
block_anim = 1088     # ghast_block
death_anim = 1089     # ghast_death
death_anim_ticks = 2

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.iron_mace", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.iron_dagger", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.bronze_kiteshield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.bodyrune", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.airrune", "weight": 3, "count": 4},   # wiki
            {"obj": "obj.chaosrune", "weight": 1, "count": 4},   # wiki
            {"obj": "obj.cosmicrune", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.firerune", "weight": 1, "count": 7},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 10},   # wiki
            {"obj": "obj.coins", "weight": 21, "count": 18},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 26},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": 35},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.fishing_bait", "weight": 26, "count": 7},   # wiki
            {"nothing": True, "weight": 3},   # wiki
            {"obj": "obj.tinderbox", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.eye_of_newt", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.tin_ore", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 33},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
}
