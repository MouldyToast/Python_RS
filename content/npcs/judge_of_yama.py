# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Judge of Yama."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [10938]
max_hit = 12                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'magic (fire waves), melee'        # wiki
aggressive = True             # wiki
attributes = ['demon']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 186, "strength": 112, "defence": 84, "hitpoints": 260, "magic": 84, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 40, "dslash": 40, "dcrush": 40, "dmagic": 600, "dlight": 600, "dstandard": 600, "dheavy": 600}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 266.5, "category": 'Greater Demons', "masters": ['chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'In the name of Yama, you will be judged.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4678    # demon_update_attack
block_anim = 4676     # demon_update_defend
death_anim = 4677     # demon_update_death
death_anim_ticks = 6
extra_anims = {'demon_update_fireball_spotanim': 4631, 'demon_update_attack_greater': 4679, 'demon_update_attack_lesser': 4680}   # db — review for spec use
