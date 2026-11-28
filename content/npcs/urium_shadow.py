# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Urium Shadow."""
template = "melee"
npc_ids = [6143]
max_hit = 13                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("wind", 40)   # wiki
stats = {"attack": 138, "strength": 116, "defence": 100, "hitpoints": 130, "magic": 0, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 130.0, "category": 'Shades', "masters": ['mazchna', 'vannaka']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A shadowy sort of entity, kind of creepy looking.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1283    # shade_attack
block_anim = 1286     # shade_block
extra_anims = {'shade_attack_wall': 1284, 'shade_attack2': 1285}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.shade_bones6"},   # cache param_46 (= wiki)
    ],
}
