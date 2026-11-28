# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dagannoth spawn."""
template = "melee"
npc_ids = [3184]
max_hit = 4                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 35)   # wiki
stats = {"attack": 50, "strength": 35, "defence": 25, "hitpoints": 35, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 35.0, "category": 'Dagannoth', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
examine = 'A teeny-tiny horror from the ocean depths...'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1341    # horror_dagannoth_attack
block_anim = 1340     # horror_dagannoth_defend
death_anim = 1342     # horror_dagannoth_death
death_anim_ticks = 3
extra_anims = {'horror_dagannoth_rangeattack': 1343}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.waterrune", "weight": 10, "count": 3},   # wiki
            {"obj": "obj.raw_tuna", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.raw_herring", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.raw_sardine", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 16},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 25},   # wiki
            {"obj": "obj.seaweed", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.feather", "weight": 38, "count": 2},   # wiki
            {"obj": "obj.fishing_bait", "weight": 10, "count": 3},   # wiki
            {"obj": "obj.smalloysterpearls", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.water_talisman", "weight": 10, "count": 1},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_dagganoth_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 128, "clue": "easy"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
