# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Big frog."""
template = "melee"
npc_ids = [478]
max_hit = 3                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 25)   # wiki
stats = {"attack": 25, "strength": 20, "defence": 15, "hitpoints": 25, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = "It didn't get that big eating flies."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1793    # giant_frog_attack
block_anim = 1794     # giant_frog_block
death_anim = 1795     # giant_frog_death
death_anim_ticks = 3

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Big frog leg' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.waterrune", "weight": 10, "count": 12},   # wiki
            {"obj": "obj.earthrune", "weight": 10, "count": 12},   # wiki
            {"obj": "obj.naturerune", "weight": 7, "count": 4},   # wiki
            {"obj": "obj.cosmicrune", "weight": 6, "count": 2},   # wiki
            {"obj": "obj.coins", "weight": 32, "count": 5},   # wiki
            {"obj": "obj.coins", "weight": 19, "count": 15},   # wiki
            {"obj": "obj.water_talisman", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.earth_talisman", "weight": 1, "count": 1},   # wiki
        ],
    },
}
