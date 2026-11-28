# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Crocodile."""
template = "melee"
npc_ids = [4184, 11581, 11582]
max_hit = 6                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
respawn = 40                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 40)   # wiki
stats = {"attack": 53, "strength": 54, "defence": 54, "hitpoints": 62, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 12, "dcrush": 22, "dmagic": 10, "dlight": 20, "dstandard": 20, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 62.0, "category": 'Crocodiles', "masters": ['vannaka']}   # wiki
examine = 'Never smile at a...'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2039    # croc_attack
block_anim = 2035     # croc_parry
death_anim = 2038     # croc_death
death_anim_ticks = 1
extra_anims = {'croc_attack_merge': 9804}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 20,
        "entries": [
            {"shared": "herb", "weight": 1},   # wiki
        ],
    },
}
