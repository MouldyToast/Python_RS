# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Vardorvis."""
template = "melee"
npc_ids = [13656]
max_hit = 30                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 35)   # wiki
stats = {"attack": 200, "strength": 250, "defence": 25, "hitpoints": 1000, "magic": 300, "ranged": 0}   # wiki
bonuses = {"attbns": 200, "strbns": 10, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 200, "dslash": 65, "dcrush": 85, "dmagic": 400, "dlight": 300, "dstandard": 300, "dheavy": 300}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"category": 'Bosses', "masters": ['konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'How does he suck blood now?'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 10340   # npc_vardorvis_01_melee_01
block_anim = 10337    # npc_vardorvis_01_idle_01 (idle fallback)
death_anim = 10346    # npc_vardorvis_01_death_01
attack_sounds = ['synth_7075', 'synth_7116', 'synth_7113']
death_sounds = ['synth_7065', 'synth_7157', 'synth_7052']
extra_anims = {'npc_vardorvis_01_spawn_01': 10345, 'npc_vardorvis_01_death_01_pet': 10347}   # db — review for spec use
