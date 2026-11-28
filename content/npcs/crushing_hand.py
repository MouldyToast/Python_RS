# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Crushing hand."""
template = "melee"
npc_ids = [7388]
max_hit = 5                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = False             # wiki
attributes = ['undead']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 45, "strength": 42, "defence": 14, "hitpoints": 55, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 550.0, "category": 'Crawling Hands', "masters": ['turael', 'spria', 'mazchna']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'That is quite some-thing.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1592    # crawlinghand_attack
block_anim = 1591     # crawlinghand_defend
death_anim = 1590     # crawlinghand_death
death_anim_ticks = 4

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.leather_gloves", "weight": 21, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.wolfengloves_purple", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.wolfengloves_tangerine", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.wolfengloves_crimson", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.wolfengloves_ocean", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.gold_ring", "weight": 3, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.sapphire_ring", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.emerald_ring", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 21, "count": 5, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 23, "count": 8, "rolls": 3},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
    },
    "tertiary": [
        # {"num": 1, "den": 500},  # VERIFY unresolved: wiki name 'Crawling hand (item)'
    ],
}
