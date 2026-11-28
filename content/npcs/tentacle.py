# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Tentacle."""
template = "melee"
npc_ids = [5643, 5646]
max_hit = 12                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 115, "strength": 76, "defence": 75, "hitpoints": 75, "magic": 50, "ranged": 115}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = "I'm glad I can't see the rest of it!"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3618    # tentacle_monster_attack
block_anim = 3619     # tentacle_monster_block
death_anim = 3620     # tentacle_monster_death
death_anim_ticks = 2
extra_anims = {'tentacle_monster_spawn': 3860}   # db — review for spec use
