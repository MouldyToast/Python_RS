# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Tree spirit."""
template = "melee"
npc_ids = [1866]
max_hit = 14                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 35)   # wiki
stats = {"attack": 130, "strength": 130, "defence": 130, "hitpoints": 170, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = -97.5   # wiki
examine = 'A very angry nymph.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 94      # dryhad_attack
block_anim = 95       # dryhad_block
death_anim = 97       # dryhad_death
death_anim_ticks = 1

drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.steel_axe", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.mithril_axe", "weight": 20, "count": 1},   # wiki
            {"obj": "obj.adamant_axe", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.rune_axe", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.naturerune", "weight": 31, "count": 22},   # wiki
            {"obj": "obj.naturerune", "weight": 2, "count": 10},   # wiki
            {"obj": "obj.naturerune", "weight": 2, "count": 5},   # wiki
            {"obj": "obj.naturerune", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.unidentified_snapdragon", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.unidentified_toadflax", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.knife", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 15},   # wiki
            {"shared": "rareSeed", "weight": 14},   # wiki
            {"shared": "gem", "weight": 8},   # wiki
        ],
    },
}
