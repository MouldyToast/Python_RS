# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Flaming pyrelord — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [12453]
spell = "fire_wave"          # inferred: cb=338        VERIFY
attack_rate = 4                # wiki attack_speed
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = ['demon']                # wiki
elemental_weakness = ("water", 100)   # wiki
stats = {"attack": 150, "strength": 200, "defence": 150, "hitpoints": 750, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 18, "dslash": 18, "dcrush": 18, "dmagic": 150, "dlight": 18, "dstandard": 18, "dheavy": 18}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A large demonic being of fire.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1582    # pyrefiend_attack
block_anim = 1581     # pyrefiend_defend
death_anim = 1580     # pyrefiend_death
death_anim_ticks = 2
