# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Reanimated giant."""
template = "melee"
npc_ids = [7027]
max_hit = 6                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 18, "strength": 22, "defence": 26, "hitpoints": 35, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 18, "strbns": 16, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 35.0, "category": 'Hill Giants', "masters": ['mazchna', 'vannaka']}   # wiki
examine = 'This creature has been dragged back from the grave.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4652    # giant_update_basic_attack
block_anim = 4651     # giant_update_basic_defend
death_anim = 4653     # giant_update_basic_death
death_anim_ticks = 5

drops = {
    "main": {
        "total": 5000,
        "entries": [
            {"obj": "obj.champions_challenge_giant", "weight": 1, "count": 1},   # wiki
        ],
    },
}
