# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Yt-HurKot."""
# classification: wiki attack_style override ('crush')
template = "melee"
npc_ids = [7701, 7705, 10624]
max_hit = 18                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 165, "strength": 125, "defence": 100, "hitpoints": 90, "magic": 150, "ranged": 150}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 100, "mbns": 0, "arange": 80, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 130, "dlight": 130, "dstandard": 130, "dheavy": 130}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 90.0, "category": 'TzHaar', "masters": ['chaeldar', 'nieve', 'duradel']}   # wiki
examine = 'Mini menace.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2637    # lizard_cleric_attack
block_anim = 2635     # lizard_cleric_defend
death_anim = 2638     # lizard_cleric_death
death_anim_ticks = 3
extra_anims = {'lizard_cleric_heal_spot': 2640}   # db — review for spec use
