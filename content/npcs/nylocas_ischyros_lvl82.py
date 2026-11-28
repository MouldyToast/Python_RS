# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Nylocas Ischyros."""
# classification: wiki attack_style override ('stab')
template = "melee"
npc_ids = [10777, 10783]
max_hit = 10                    # wiki
attack_rate = 3                # cache param_14
attack_style = 'stab'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 15)   # wiki
stats = {"attack": 100, "strength": 90, "defence": 6, "hitpoints": 3, "magic": 6, "ranged": 100}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 400, "mbns": 360, "arange": 0, "rngbns": -6, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "One of Verzik's pets."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8004    # top_spider_melee_attack
block_anim = 8002     # top_spider_melee_idle (idle fallback)
death_anim = 8005     # top_spider_melee_death
death_anim_ticks = 5
attack_sounds = ['synth_3932']
death_sounds = ['synth_3980', 'synth_4011', 'synth_3992']
extra_anims = {'top_spider_melee_death_detonate': 8006, 'top_spider_melee_spawn': 8075, 'top_spider_melee_spawn_noloop': 9030, 'top_spider_melee_attack_quiet': 14387, 'top_spider_melee_death_quiet': 14388}   # db — review for spec use
