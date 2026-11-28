# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Mouse."""
template = "melee"
npc_ids = [5127, 5128]
max_hit = 9                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 35                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 95, "strength": 80, "defence": 86, "hitpoints": 70, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 30, "dslash": 55, "dcrush": 65, "dmagic": 50, "dlight": 60, "dstandard": 60, "dheavy": 60}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A huge mouse. It looks hungry...'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6519    # grim_giant_mouse_attack
block_anim = 6520     # grim_giant_mouse_defend
death_anim = 6521     # grim_giant_mouse_death
death_anim_ticks = 4

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 4,
        "entries": [
            {"obj": "obj.cheese", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": "12..131"},   # wiki
        ],
    },
}
