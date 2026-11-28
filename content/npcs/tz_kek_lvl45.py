# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Tz-Kek."""
# classification: wiki attack_style override ('crush')
template = "melee"
npc_ids = [2191, 2192, 3118, 3119]
max_hit = 7                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 40, "strength": 60, "defence": 30, "hitpoints": 20, "magic": 30, "ranged": 60}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 20.0, "category": 'TzHaar', "masters": ['chaeldar', 'nieve', 'duradel']}   # wiki
examine = 'Looks like living lava...'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2625    # lavabeast_attack
block_anim = 2626     # lavabeast_defend
death_anim = 2627     # lavabeast_death
death_anim_ticks = 2
