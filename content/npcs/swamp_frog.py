# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Swamp frog."""
template = "melee"
npc_ids = [8578]
max_hit = 3                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 20)   # wiki
stats = {"attack": 25, "strength": 20, "defence": 15, "hitpoints": 25, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Balances on wet logs during thick fog.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1793    # giant_frog_attack
block_anim = 1794     # giant_frog_block
death_anim = 1795     # giant_frog_death
death_anim_ticks = 3

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
}
