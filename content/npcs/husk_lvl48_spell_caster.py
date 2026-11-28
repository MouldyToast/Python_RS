# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Husk — spell caster."""
template = "spell_caster"
npc_ids = [9454]
spell = "water_blast"          # inferred: wiki max_hit=14        VERIFY
max_hit = 14                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 20, "hitpoints": 20, "magic": 80, "ranged": 80}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 20, "dcrush": 20, "dmagic": 80, "dlight": 80, "dstandard": 80, "dheavy": 80}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Was it human once?'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8565    # husk_magic_attack
block_anim = 8562     # husk_idle (idle fallback)
death_anim = 8566     # husk_death
death_anim_ticks = 3
extra_anims = {'husk_ranged_attack': 8564, 'husk_spawn': 8567}   # db — review for spec use
