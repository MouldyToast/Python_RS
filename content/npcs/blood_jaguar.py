# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Blood jaguar."""
template = "melee"
npc_ids = [13021]
max_hit = 5                    # wiki
attack_rate = 6                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 15)   # wiki
stats = {"attack": 40, "strength": 40, "defence": 28, "hitpoints": 100, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Bloody oversized cats...'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9092    # npc_lynx_combat_melee
block_anim = 9091     # npc_lynx_combat_idle (idle fallback)
death_anim = 9093     # npc_lynx_combat_death
death_anim_ticks = 4
extra_anims = {'npc_lynx_combat_spawn': 9094}   # db — review for spec use
