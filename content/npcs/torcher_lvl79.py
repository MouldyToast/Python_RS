# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Torcher."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [1720, 1721]
max_hit = 11                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 0, "strength": 0, "defence": 73, "hitpoints": 57, "magic": 97, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Burn baby, burn!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3882    # torcher_attack
block_anim = 3880     # torcher_defend
death_anim = 3881     # torcher_death
death_anim_ticks = 3
