# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Poison spider."""
template = "melee"
npc_ids = [5373]
max_hit = 4                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 40)   # wiki
stats = {"attack": 28, "strength": 28, "defence": 28, "hitpoints": 25, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 17, "dcrush": 10, "dmagic": 14, "dlight": 14, "dstandard": 14, "dheavy": 14}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"category": 'Spiders', "masters": ['turael', 'spria']}   # wiki
poisonous = {"damage": 3}   # wiki — poisons the player on hit
examine = 'A nasty, poisonous arachnid.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5327    # spider_update_attack
block_anim = 5320     # spider_update_defend_large
death_anim = 5321     # spider_update_death_large
death_anim_ticks = 3
extra_anims = {'spider_update_attack_large': 5319, 'spider_update_defend': 5328, 'spider_update_death': 5329, 'spider_update_tbw_bush_attack': 5333}   # db — review for spec use

# drops VERIFY (scraper): clue (beginner): unparseable rarity 'Rare'
drops = {
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
    ],
}
