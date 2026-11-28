# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Asyn shadow."""
template = "melee"
npc_ids = [5632]
max_hit = 11                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("wind", 40)   # wiki
stats = {"attack": 110, "strength": 96, "defence": 80, "hitpoints": 94, "magic": 50, "ranged": 50}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 94.0, "category": 'Shades', "masters": ['mazchna', 'vannaka']}   # wiki
examine = 'The shadowy remains of a long-departed soul.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1283    # shade_attack
block_anim = 1286     # shade_block
extra_anims = {'shade_attack_wall': 1284, 'shade_attack2': 1285}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.shade_bones4"},   # cache param_46 (= wiki)
    ],
}
