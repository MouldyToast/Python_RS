# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Thrantax the Mighty."""
template = "melee"
npc_ids = [3518]
max_hit = 9                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 80, "strength": 80, "defence": 80, "hitpoints": 80, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A terrifying spirit.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5540    # ghost_update_tendrill_attack
block_anim = 5541     # ghost_update_tendrill_defend
death_anim = 5542     # ghost_update_tendrill_death
death_anim_ticks = 6
extra_anims = {'ghost_update_tendrill_attack_merge': 10119, 'ghost_update_tendrill_attack_thrall': 11101, 'ghost_update_tendrill_death_thrall': 11595, 'ghost_update_tendrill_defend_thrall': 11744}   # db — review for spec use
