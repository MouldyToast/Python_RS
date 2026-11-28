# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Spawn."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [8056]
max_hit = 11                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 100, "strength": 100, "defence": 60, "hitpoints": 80, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 1, "mbns": 0, "arange": 1, "rngbns": 0, "dstab": 5, "dslash": 15, "dcrush": 15, "dmagic": 0, "dlight": 5, "dstandard": 5, "dheavy": 5}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": True, "burn": False}   # wiki
examine = 'What in the world is that?'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7890    # ds2_spawn_attack
block_anim = 7889     # ds2_spawn_defend
death_anim = 7891     # ds2_spawn_death
death_anim_ticks = 2
