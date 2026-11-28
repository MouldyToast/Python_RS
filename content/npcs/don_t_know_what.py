# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Don't Know What."""
template = "ranged"
npc_ids = [8439]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 10                    # wiki
attack_rate = 3                # cache param_14
attack_style = 'ranged, crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 40)   # wiki
stats = {"attack": 120, "strength": 90, "defence": 160, "hitpoints": 220, "magic": 60, "ranged": 115}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 40, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 200, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A troll of Weiss.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8158    # my2arm_troll_attack_melee
block_anim = 8156     # my2arm_troll_idle_knuckledrag (idle fallback)
death_anim = 8160     # my2arm_troll_death
death_anim_ticks = 4
extra_anims = {'my2arm_troll_attack_ranged': 8159}   # db — review for spec use
