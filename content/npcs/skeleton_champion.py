# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Skeleton Champion."""
# classification: wiki attack_style override ('ranged')
template = "ranged"
npc_ids = [3358]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 5                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("wind", 35)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 34, "hitpoints": 58, "magic": 1, "ranged": 36}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Champion of the skeletons.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5512    # skeleton_update_champion_attack
block_anim = 5513     # skeleton_update_champion_defend
death_anim = 5514     # skeleton_update_champion_death
death_anim_ticks = 6
extra_anims = {'skeleton_update_champion_attack_thrall': 13672, 'skeleton_update_champion_defend_thrall': 13673, 'skeleton_update_champion_death_thrall': 13674}   # db — review for spec use
