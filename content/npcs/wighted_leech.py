# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Wighted Leech."""
template = "melee"
npc_ids = [12335]
max_hit = 6                    # wiki
attack_rate = 2                # cache param_14
attack_style = 'typeless melee'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 5, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100}   # wiki
examine = 'I should avoid this at all costs.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2181    # abyssal_leech_attack
block_anim = 2182     # abyssal_leech_defend
death_anim = 2183     # abyssal_leech_death
death_anim_ticks = 2
