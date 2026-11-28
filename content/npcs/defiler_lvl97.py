# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Defiler."""
# classification: wiki attack_style override ('ranged')
template = "ranged"
npc_ids = [1732, 1733]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 13                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 0, "strength": 0, "defence": 65, "hitpoints": 97, "magic": 0, "ranged": 117}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Duck!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3920    # defiler_attack
block_anim = 3921     # defiler_defend
death_anim = 3922     # defiler_death
death_anim_ticks = 3
