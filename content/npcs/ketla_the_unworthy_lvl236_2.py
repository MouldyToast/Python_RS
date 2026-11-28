# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ketla the Unworthy."""
template = "ranged"
npc_ids = [12329]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 18                    # wiki
attack_rate = 3                # cache param_14
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 0, "strength": 0, "defence": 130, "hitpoints": 200, "magic": 130, "ranged": 160}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 80, "rngbns": 6, "dstab": 60, "dslash": 30, "dcrush": 80, "dmagic": 200, "dlight": 70, "dstandard": 70, "dheavy": 70}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A vengeful spirit corrupted by dark magic.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7863    # dwarf_crossbow_attack
block_anim = 100      # dwarf_block
death_anim = 102      # dwarf_death
death_anim_ticks = 1
