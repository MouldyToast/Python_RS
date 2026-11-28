# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Spinner."""
template = "melee"
npc_ids = [1712]
max_hit = 4                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 32, "strength": 32, "defence": 118, "hitpoints": 101, "magic": 82, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Eeewww!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3908    # spinner_attack
block_anim = 3909     # spinner_defend
death_anim = 3910     # spinner_death
death_anim_ticks = 2
