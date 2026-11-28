# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Abomination."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [8262]
max_hit = 23                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'slash, ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 110, "strength": 110, "defence": 110, "hitpoints": 200, "magic": 110, "ranged": 110}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 80, "dslash": 80, "dcrush": 80, "dmagic": 20, "dlight": 180, "dstandard": 180, "dheavy": 180}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = 5.0   # wiki
examine = 'Some of its features are worryingly human.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8025    # myq4_abomination_melee
block_anim = 8027     # myq4_abomination_defend
death_anim = 8024     # myq4_abomination_death
death_anim_ticks = 3
extra_anims = {'myq4_abomination_range': 8026}   # db — review for spec use
