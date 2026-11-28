# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Typhor."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [9296]
max_hit = 20                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'magic, melee'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 186, "strength": 186, "defence": 186, "hitpoints": 360, "magic": 186, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 30, "dslash": 30, "dcrush": 0, "dmagic": 30, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 360.0, "category": 'Basilisks', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": True, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A servant of the Jormungand.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1546    # basilisk_attack
block_anim = 1547     # basilisk_defend
death_anim = 8501     # basilisk_knight_death
death_anim_ticks = 6
extra_anims = {'basilisk_death': 1548, 'basilisk_knight_melee': 8499, 'basilisk_knight_magic': 8500}   # db — review for spec use
