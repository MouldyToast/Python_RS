# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Giant spider."""
template = "melee"
npc_ids = [3017]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 30                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 5, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": -10, "strbns": -10, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -10, "dslash": -10, "dcrush": -10, "dmagic": -10, "dlight": -10, "dstandard": -10, "dheavy": -10}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 5.0, "category": 'Spiders', "masters": ['turael', 'spria', 'krystilia']}   # wiki
examine = 'I think this spider has been genetically modified.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5327    # spider_update_attack
block_anim = 5320     # spider_update_defend_large
death_anim = 5321     # spider_update_death_large
death_anim_ticks = 3
extra_anims = {'spider_update_attack_large': 5319, 'spider_update_defend': 5328, 'spider_update_death': 5329, 'spider_update_tbw_bush_attack': 5333}   # db — review for spec use

drops = {
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 15, "condition": "wilderness"},   # wiki
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 128, "clue": "beginner"},   # wiki
    ],
}
