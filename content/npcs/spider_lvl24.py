# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Spider."""
template = "melee"
npc_ids = [2478]
max_hit = 6                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 27                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 21, "strength": 21, "defence": 21, "hitpoints": 22, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 35, "strbns": 58, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 53, "dslash": 53, "dcrush": 53, "dmagic": 53, "dlight": 53, "dstandard": 53, "dheavy": 53}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 22.0, "category": 'Spiders', "masters": ['turael', 'spria', 'krystilia']}   # wiki
examine = 'Incey wincey... with a nasty bite.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6249    # small_spider_update_attack
block_anim = 6250     # small_spider_update_defend
death_anim = 6251     # small_spider_update_death
death_anim_ticks = 3
extra_anims = {'small_spider_update_attack_sound': 10039, 'small_spider_update_defend_sound': 10040}   # db — review for spec use

drops = {
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 15, "condition": "wilderness"},   # wiki
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 128, "clue": "beginner"},   # wiki
    ],
}
