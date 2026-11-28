# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Lesser Demon Champion."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [3357]
attack_rate = 4                # wiki attack_speed
attack_style = 'slash, magic'        # wiki
# max_hit above is first of wiki "15 (melee), 14 (Magic)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = ['demon']                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 136, "strength": 140, "defence": 142, "hitpoints": 148, "magic": 136, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Champion of the lesser demons.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4678    # demon_update_attack
block_anim = 4676     # demon_update_defend
death_anim = 4677     # demon_update_death
death_anim_ticks = 6
extra_anims = {'demon_update_fireball_spotanim': 4631, 'demon_update_attack_greater': 4679, 'demon_update_attack_lesser': 4680}   # db — review for spec use
