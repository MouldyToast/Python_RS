# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ice spider."""
template = "melee"
npc_ids = [3022, 10722, 13798]
max_hit = 6                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 30                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 100)   # wiki
stats = {"attack": 50, "strength": 55, "defence": 43, "hitpoints": 65, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 17, "dcrush": 12, "dmagic": 13, "dlight": 13, "dstandard": 13, "dheavy": 13}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 65.0, "category": 'Spiders', "masters": ['turael', 'spria', 'krystilia']}   # wiki
examine = 'I think this spider has been genetically modified.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5327    # spider_update_attack
block_anim = 5320     # spider_update_defend_large
death_anim = 5321     # spider_update_death_large
death_anim_ticks = 3
extra_anims = {'spider_update_attack_large': 5319, 'spider_update_defend': 5328, 'spider_update_death': 5329, 'spider_update_tbw_bush_attack': 5333}   # db — review for spec use

# drops VERIFY (scraper): tertiary row skipped, unparseable rarity: 'Frozen tear' rarity=''
drops = {
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 128, "clue": "beginner"},   # wiki
        # {"num": 1, "den": 964},  # VERIFY unresolved: wiki name 'Tooth half of key (moon key)'
    ],
}
