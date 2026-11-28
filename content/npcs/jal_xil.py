# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Jal-Xil."""
template = "ranged"
npc_ids = [7698, 7702]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged, crush'        # wiki
# max_hit above is first of wiki "46 (Ranged), 19 (Melee)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 140, "strength": 180, "defence": 60, "hitpoints": 125, "magic": 90, "ranged": 250}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 40, "rngbns": 50, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 125.0, "category": 'TzHaar', "masters": ['chaeldar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
examine = 'Holy projectile.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7604    # jalxil_attack_melee
block_anim = 7607     # jalxil_defend
death_anim = 7606     # jalxil_death
death_anim_ticks = 3
extra_anims = {'jalxil_attack_ranged': 7605}   # db — review for spec use
