# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Yt-HurKot."""
# classification: wiki attack_style override ('crush')
template = "melee"
npc_ids = [3128]
max_hit = 14                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 140, "strength": 100, "defence": 60, "hitpoints": 60, "magic": 120, "ranged": 120}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 100, "dlight": 100, "dstandard": 100, "dheavy": 100}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 60.0, "category": 'TzHaar', "masters": ['chaeldar', 'nieve', 'duradel']}   # wiki
examine = 'Mini menace.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2637    # lizard_cleric_attack
block_anim = 2635     # lizard_cleric_defend
death_anim = 2638     # lizard_cleric_death
death_anim_ticks = 3
extra_anims = {'lizard_cleric_heal_spot': 2640}   # db — review for spec use
