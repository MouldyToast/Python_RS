# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Cave abomination."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [12454]
max_hit = 26                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 280, "strength": 250, "defence": 142, "hitpoints": 750, "magic": 230, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'An extremely dangerous, emaciated, ape-like creature with beady red eyes.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4234    # harmless_island_jungle_horror_attack
block_anim = 4232     # harmless_island_jungle_horror_block
death_anim = 4233     # harmless_island_jungle_horror_death
death_anim_ticks = 3
extra_anims = {'harmless_island_jungle_horror_attackb': 4235}   # db — review for spec use
