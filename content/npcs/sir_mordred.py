# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Sir Mordred."""
template = "melee"
npc_ids = [3527]
max_hit = 5                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
respawn = 25                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 33, "strength": 33, "defence": 33, "hitpoints": 38, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 20, "strbns": 16, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 99, "dslash": 82, "dcrush": 45, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Leader of the Renegade Knights.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6489    # fai_varrock_guard_attack
block_anim = 6488     # fai_varrock_guard_defend
death_anim = 6490     # fai_varrock_guard_death
death_anim_ticks = 2

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
}
