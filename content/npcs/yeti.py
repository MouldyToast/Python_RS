# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Yeti."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [2847]
max_hit = 7                    # wiki
attack_rate = 4                # wiki attack_speed
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 48, "strength": 60, "defence": 39, "hitpoints": 55, "magic": 1, "ranged": 1}   # wiki
bonuses = {"strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'The abominable snowman.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 294     # yeti_attack
block_anim = 295      # yeti_block
death_anim = 297      # yeti_death
death_anim_ticks = 2
