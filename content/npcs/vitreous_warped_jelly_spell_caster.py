# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Vitreous warped Jelly — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [12457]
spell = "fire_wave"          # inferred: wiki max_hit=19        VERIFY
max_hit = 19                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 30)   # wiki
stats = {"attack": 200, "strength": 250, "defence": 50, "hitpoints": 500, "magic": 180, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "I don't think you're ready for this jelly."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1586    # jelly_attack
block_anim = 1585     # jelly_defend
death_anim = 1587     # jelly_death
death_anim_ticks = 3
