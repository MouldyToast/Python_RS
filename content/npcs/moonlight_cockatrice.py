# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Moonlight Cockatrice."""
template = "melee"
npc_ids = [13030]
max_hit = 6                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 31, "strength": 52, "defence": 39, "hitpoints": 52, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 14, "dslash": 14, "dcrush": 0, "dmagic": 14, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 52.0, "category": 'Cockatrice', "masters": ['mazchna', 'vannaka']}   # wiki
examine = 'The moonlit winged reptile.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1562    # cockatrice_attack
block_anim = 1560     # cockatrice_defend
death_anim = 1563     # cockatrice_death
death_anim_ticks = 1

# drops VERIFY (scraper): clue (medium): unparseable rarity 'Rare'
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.mithril_sword", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mithril_dagger", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.iron_armoured_boots", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_javelin", "weight": 1, "count": 5},   # wiki
            {"obj": "obj.mithril_longsword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.naturerune", "weight": 6, "count": 5},   # wiki
            {"obj": "obj.naturerune", "weight": 4, "count": 8},   # wiki
            {"obj": "obj.naturerune", "weight": 2, "count": 10},   # wiki
            {"obj": "obj.lawrune", "weight": 3, "count": 5},   # wiki
            {"obj": "obj.waterrune", "weight": 2, "count": 10},   # wiki
            {"obj": "obj.firerune", "weight": 2, "count": 15},   # wiki
            {"obj": "obj.coins", "weight": 12, "count": 125},   # wiki
            {"obj": "obj.coins", "weight": 4, "count": 62},   # wiki
            {"obj": "obj.coins", "weight": 16, "count": 50},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 42},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 30},   # wiki
            {"obj": "obj.coins", "weight": 12, "count": 15},   # wiki
            {"obj": "obj.limpwurt_root", "weight": 21, "count": 1},   # wiki
            {"nothing": True, "weight": 1},   # wiki
            {"shared": "herb", "weight": 10},   # wiki
            {"shared": "seed", "weight": 18},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.mystic_boots_light", "num": 1, "den": 512},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.poh_trophydrop_cockatrice", "num": 1, "den": 1000},   # wiki
    ],
}
