# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Imp Champion."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [3355]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'melee, ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 5, "strength": 5, "defence": 5, "hitpoints": 40, "magic": 1, "ranged": 5}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Champion of the imps.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 169     # imp_attack
block_anim = 170      # imp_block
death_anim = 172      # imp_death
death_anim_ticks = 3
extra_anims = {'imp_update_champion_attack': 5285}   # db — review for spec use
