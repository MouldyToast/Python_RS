# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Lava beast."""
# classification: wiki attack_style override ('ranged')
template = "ranged"
npc_ids = [7817]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 18                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 100)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 70, "magic": 20, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 140, "dcrush": 50, "dmagic": -30, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "Rargh, I'm a lava monster!"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7678    # fossil_npc_lavabeast_attack
block_anim = 7679     # fossil_npc_lavabeast_defend
extra_anims = {'fossil_npc_lavabeast_spawn': 7675}   # db — review for spec use
