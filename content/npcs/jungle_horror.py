# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Jungle horror."""
template = "melee"
npc_ids = [1042, 1043, 1044, 1045, 1046]
max_hit = 8                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 25)   # wiki
stats = {"attack": 70, "strength": 70, "defence": 55, "hitpoints": 45, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 45.0, "category": 'Jungle Horrors', "masters": ['vannaka', 'chaeldar']}   # wiki
examine = 'A horrible, emaciated ape like creature with beady red eyes.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4234    # harmless_island_jungle_horror_attack
block_anim = 4232     # harmless_island_jungle_horror_block
death_anim = 4233     # harmless_island_jungle_horror_death
death_anim_ticks = 3
extra_anims = {'harmless_island_jungle_horror_attackb': 4235}   # db — review for spec use

# drops VERIFY (scraper): main weights sum 134 > modal denominator 129; total widened
drops = {
    "always": [
        {"obj": "obj.bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 134,
        "entries": [
            {"obj": "obj.iron_warhammer", "weight": 18, "count": 1},   # wiki
            {"obj": "obj.iron_kiteshield", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.iron_spear", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.iron_javelin", "weight": 2, "count": 5},   # wiki
            {"obj": "obj.naturerune", "weight": 7, "count": 2},   # wiki
            {"obj": "obj.naturerune", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.naturerune", "weight": 10, "count": 4},   # wiki
            {"obj": "obj.deathrune", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.iron_ore", "weight": 27, "count": 1},   # wiki
            {"obj": "obj.cert_teak_logs", "weight": 9, "count": 3, "noted": True},   # wiki
            {"obj": "obj.mahogany_logs", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.pineapple", "weight": 8, "count": 2},   # wiki
            {"obj": "obj.bones", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.big_bones", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.big_bones", "weight": 2, "count": 3},   # wiki
            {"nothing": True, "weight": 2},   # wiki
            {"shared": "herb", "weight": 6},   # wiki
            {"shared": "seed", "weight": 15},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.arceuus_corpse_horror", "num": 1, "den": 40},   # wiki
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 128, "clue": "medium"},   # wiki
    ],
}
