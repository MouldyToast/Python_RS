# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Xamphur — spell caster."""
template = "spell_caster"
npc_ids = [10955, 10956]
spell = "wind_wave"          # inferred: wiki max_hit=18        VERIFY
max_hit = 18                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 0, "strength": 0, "defence": 100, "hitpoints": 450, "magic": 140, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 20, "mbns": 12, "arange": 0, "rngbns": 0, "dstab": 180, "dslash": 180, "dcrush": 180, "dmagic": 260, "dlight": 30, "dstandard": 30, "dheavy": 30}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'If evil had a look, this would be it.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9064    # npc_xamphur_combat_attack_grasp
block_anim = 9063     # npc_xamphur_combat_idle (idle fallback)
