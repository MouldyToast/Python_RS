# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Yt-MejKot."""
# classification: wiki attack_style override ('crush')
template = "melee"
npc_ids = [3123, 3124]
max_hit = 25                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 160, "strength": 240, "defence": 120, "hitpoints": 80, "magic": 120, "ranged": 240}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 80.0, "category": 'TzHaar', "masters": ['chaeldar', 'nieve', 'duradel']}   # wiki
examine = 'Holy reptile...'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2637    # lizard_cleric_attack
block_anim = 2635     # lizard_cleric_defend
death_anim = 2638     # lizard_cleric_death
death_anim_ticks = 3
extra_anims = {'lizard_cleric_heal_spot': 2640}   # db — review for spec use
