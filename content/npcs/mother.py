# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Mother."""
template = "ranged"
npc_ids = [8428, 8429, 8430]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 16                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'ranged, crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 150, "strength": 150, "defence": 170, "hitpoints": 235, "magic": 60, "ranged": 105}   # wiki
bonuses = {"attbns": 60, "strbns": 50, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 200, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = 7.5   # wiki
examine = 'Not a good father.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8158    # my2arm_troll_attack_melee
block_anim = 8154     # my2arm_troll_idle (idle fallback)
death_anim = 8160     # my2arm_troll_death
death_anim_ticks = 4
extra_anims = {'my2arm_troll_attack_ranged': 8159}   # db — review for spec use
