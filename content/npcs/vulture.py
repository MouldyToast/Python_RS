# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Vulture."""
template = "melee"
npc_ids = [1267, 1268]
max_hit = 5                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 20)   # wiki
stats = {"attack": 40, "strength": 40, "defence": 10, "hitpoints": 10, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 10.0, "category": 'Birds', "masters": ['turael', 'spria']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100}   # wiki
examine = 'If you see them circling: run.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2019    # vulture_ground_attack
block_anim = 2020     # vulture_ground_block
death_anim = 2021     # vulture_ground_death
death_anim_ticks = 3

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.rag_vulture_bone", "num": 1, "den": 4},   # wiki
    ],
}
