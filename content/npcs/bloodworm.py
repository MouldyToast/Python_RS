# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bloodworm."""
template = "melee"
npc_ids = [1678]
max_hit = 3                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 80, "strength": 20, "defence": 35, "hitpoints": 45, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'I think I should keep my distance...'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2070    # bloodworm_attack
block_anim = 2072     # bloodworm_block
death_anim = 2073     # bloodworm_death
death_anim_ticks = 3

drops = {
    "always": [
        # {"obj": None},  # VERIFY unresolved: wiki name 'Nothing'
    ],
}
