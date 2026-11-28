# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Zemouregal Summon."""
template = "melee"
npc_ids = [15558]
max_hit = 16                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 250, "strength": 150, "defence": 150, "hitpoints": 35, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A tightly-wrapped monster.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5549    # mummy_update_civillian_attack
block_anim = 5550     # mummy_update_civillian_defend
death_anim = 5555     # mummy_update_death
death_anim_ticks = 5
