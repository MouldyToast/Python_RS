# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Vitreous Jelly."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [7399]
max_hit = 17                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magical melee'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 30)   # wiki
stats = {"attack": 170, "strength": 150, "defence": 220, "hitpoints": 190, "magic": 150, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 1900.0, "category": 'Jellies', "masters": ['vannaka', 'chaeldar', 'konar']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "I don't think you're ready for this jelly."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1586    # jelly_attack
block_anim = 1585     # jelly_defend
death_anim = 1587     # jelly_death
death_anim_ticks = 3
