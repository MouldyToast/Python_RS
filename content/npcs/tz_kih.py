# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Tz-Kih."""
# classification: wiki attack_style override ('stab')
template = "melee"
npc_ids = [2189, 2190, 3116, 3117]
max_hit = 4                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 20, "strength": 30, "defence": 15, "hitpoints": 10, "magic": 15, "ranged": 30}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 10.0, "category": 'TzHaar', "masters": ['chaeldar', 'nieve', 'duradel']}   # wiki
examine = 'Some kind of bat...'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2621    # firebat_attack
block_anim = 2622     # firebat_defend
death_anim = 2620     # firebat_death
death_anim_ticks = 1
