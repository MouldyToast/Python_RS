# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Strangled Lynx."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [12290]
max_hit = 5                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'typeless'        # wiki
respawn = 60                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 190, "strength": 70, "defence": 40, "hitpoints": 50, "magic": 60, "ranged": 0}   # wiki
bonuses = {"strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 30, "dslash": 20, "dcrush": 30, "dmagic": 10}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "Who's an infected kitty?"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9092    # npc_lynx_combat_melee
block_anim = 9091     # npc_lynx_combat_idle (idle fallback)
death_anim = 9093     # npc_lynx_combat_death
death_anim_ticks = 4
extra_anims = {'npc_lynx_combat_spawn': 9094}   # db — review for spec use
