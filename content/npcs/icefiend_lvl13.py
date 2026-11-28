# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Icefiend."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [4813]
max_hit = 2                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magical melee'        # wiki
respawn = 15                   # wiki
aggressive = False             # wiki
attributes = ['demon']                # wiki
elemental_weakness = ("fire", 100)   # wiki
stats = {"attack": 10, "strength": 10, "defence": 12, "hitpoints": 15, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 15.0, "category": 'Icefiends', "masters": ['turael', 'spria']}   # wiki
examine = "A small ice demon.<br>'''In the Chambers of Xeric:''' Servant of the Ice Demon."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1582    # pyrefiend_attack
block_anim = 1581     # pyrefiend_defend
death_anim = 1580     # pyrefiend_death
death_anim_ticks = 2
