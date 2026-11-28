# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Venenatis."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [6504]
max_hit = 50                    # wiki
attack_rate = 4                # default
attack_style = 'magic, stab'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 470, "strength": 490, "defence": 490, "hitpoints": 255, "magic": 150, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 260, "dslash": 260, "dcrush": 260, "dmagic": 850, "dlight": 100, "dstandard": 100, "dheavy": 100}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 388.8, "category": 'Spiders, Bosses', "masters": ['turael', 'spria', 'krystilia', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
poisonous = {"damage": 8}   # wiki — poisons the player on hit
xp_bonus = 52.5   # wiki
examine = "That'll get your arachnophobia going..."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5327    # spider_update_attack
block_anim = 5320     # spider_update_defend_large
death_anim = 5321     # spider_update_death_large
death_anim_ticks = 3
extra_anims = {'spider_update_attack_large': 5319, 'spider_update_defend': 5328, 'spider_update_death': 5329, 'spider_update_tbw_bush_attack': 5333}   # db — review for spec use
