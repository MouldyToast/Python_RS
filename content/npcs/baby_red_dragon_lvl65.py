# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Baby red dragon."""
template = "melee"
npc_ids = [137]
max_hit = 6                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 50)   # wiki
stats = {"attack": 55, "strength": 55, "defence": 55, "hitpoints": 65, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 30, "dslash": 50, "dcrush": 50, "dmagic": 40, "dlight": 30, "dstandard": 30, "dheavy": 30}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Young, but still dangerous.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 25      # bdrag_attack
block_anim = 26       # bdrag_block
death_anim = 28       # bdrag_death
death_anim_ticks = 5
