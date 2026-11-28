# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Barrelchest."""
template = "melee"
npc_ids = [600, 6342]
max_hit = 35                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'crush, ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 170, "strength": 145, "defence": 140, "hitpoints": 134, "magic": 90, "ranged": 1}   # wiki
bonuses = {"attbns": 80, "strbns": 80, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = 10.0   # wiki
examine = "It's trying to mash you flat! Less examine, more fight!"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5894    # brain_barrelchest_normal_attack
block_anim = 5897     # brain_barrelchest_defend
death_anim = 5898     # brain_barrelchest_death
death_anim_ticks = 17
extra_anims = {'brain_barrelchest_special_attack': 5895, 'brain_barrelchest_wall_breaker_attack': 5896}   # db — review for spec use
