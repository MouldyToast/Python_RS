# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Giant lobster."""
template = "melee"
npc_ids = [15034]
max_hit = 10                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 80, "strength": 90, "defence": 60, "hitpoints": 100, "magic": 20, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 50, "dcrush": 30, "dmagic": 10, "dlight": 60, "dstandard": 60, "dheavy": 60}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
examine = 'An extremely vicious lobster.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6265    # lobster_update_attack
block_anim = 6266     # lobster_update_defend
death_anim = 6267     # lobster_update_death
death_anim_ticks = 5
