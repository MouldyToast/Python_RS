# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Scavenger beast."""
template = "melee"
npc_ids = [7549]
max_hit = 27                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 180, "strength": 180, "defence": 67, "hitpoints": 45, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A feral denizen of the caves.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 255     # skavid_attack
block_anim = 256      # skavid_block
death_anim = 258      # skavid_death
death_anim_ticks = 1

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 18,
        "entries": [
            {"obj": "obj.fishing_rod", "weight": 1, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.iron_pickaxe", "weight": 1, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.iron_axe", "weight": 1, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.hunting_butterfly_net", "weight": 1, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.hammer", "weight": 1, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.tinderbox", "weight": 1, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.lockpick", "weight": 2, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.raids_fishingbait", "weight": 2, "count": "30..50", "rolls": 2},   # wiki
            {"obj": "obj.raids_endarkened_juice", "weight": 2, "count": "5..14", "rolls": 2},   # wiki
            {"obj": "obj.raids_stinkhorn_mushroom", "weight": 2, "count": "3..11", "rolls": 2},   # wiki
            {"obj": "obj.raids_cicely", "weight": 2, "count": "3..6", "rolls": 2},   # wiki
            {"obj": "obj.raids_plank", "weight": 2, "count": 2, "rolls": 2},   # wiki
        ],
    },
}
