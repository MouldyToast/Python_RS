# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Scarred imp."""
template = "melee"
npc_ids = [12377]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = False             # wiki
attributes = ['demon']                # wiki
elemental_weakness = ("water", 10)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 50, "hitpoints": 25, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
examine = 'The Abyss has not been kind to them.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 169     # imp_attack
block_anim = 170      # imp_block
death_anim = 172      # imp_death
death_anim_ticks = 3
extra_anims = {'imp_update_champion_attack': 5285}   # db — review for spec use
