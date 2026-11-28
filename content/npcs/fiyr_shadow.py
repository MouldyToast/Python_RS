# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Fiyr Shadow."""
template = "melee"
npc_ids = [1285]
max_hit = 11                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("wind", 40)   # wiki
stats = {"attack": 120, "strength": 100, "defence": 85, "hitpoints": 110, "magic": 0, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 110.0, "category": 'Shades', "masters": ['mazchna', 'vannaka']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A shadowy sort of entity, kind of creepy looking.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1283    # shade_attack
block_anim = 1286     # shade_block
extra_anims = {'shade_attack_wall': 1284, 'shade_attack2': 1285}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.shade_bones5"},   # cache param_46 (= wiki)
    ],
}
