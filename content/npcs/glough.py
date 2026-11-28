# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Glough — spell caster."""
template = "spell_caster"
npc_ids = [7101, 7102]
spell = "fire_wave"          # inferred: wiki max_hit=61        VERIFY
max_hit = 61                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'crush, ranged, magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 260, "strength": 270, "defence": 248, "hitpoints": 575, "magic": 250, "ranged": 262}   # wiki
bonuses = {"attbns": 122, "strbns": 75, "amagic": 80, "mbns": 40, "arange": 100, "rngbns": 40, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 32.5   # wiki
examine = 'A gnome consumed by his own wrath.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4652    # giant_update_basic_attack
block_anim = 4651     # giant_update_basic_defend
death_anim = 4653     # giant_update_basic_death
death_anim_ticks = 5
