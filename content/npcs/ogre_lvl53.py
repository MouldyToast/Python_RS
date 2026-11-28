# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ogre."""
template = "melee"
npc_ids = [136, 2095, 2096]
max_hit = 7                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'crush'        # wiki
respawn = 30                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 20)   # wiki
stats = {"attack": 43, "strength": 43, "defence": 43, "hitpoints": 60, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 22, "strbns": 20, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 60.0, "category": 'Ogres', "masters": ['vannaka']}   # wiki
examine = 'A large dim looking humanoid.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 359     # ogre_attack
block_anim = 360      # ogre_block
death_anim = 361      # ogre_death
death_anim_ticks = 3
extra_anims = {'ogre_fake_death': 2090, 'ogre_breath': 2101}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"nothing": True, "weight": 109},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.rag_ogre_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.arceuus_corpse_ogre", "num": 1, "den": 30},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
