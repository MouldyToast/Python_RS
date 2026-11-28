# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Black golem."""
template = "melee"
npc_ids = [4742]
max_hit = 4                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 80, "strength": 30, "defence": 80, "hitpoints": 80, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 300, "dslash": 300, "dcrush": 1, "dmagic": 300, "dlight": 300, "dstandard": 300, "dheavy": 300}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = 5.0   # wiki
examine = 'An animated clay statue.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2917    # clay_golem_attack
block_anim = 2918     # clay_golem_defend
death_anim = 2919     # clay_golem_death
death_anim_ticks = 2
