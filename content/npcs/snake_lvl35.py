# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Snake."""
template = "melee"
npc_ids = [1037]
max_hit = 3                    # wiki
attack_rate = 3                # cache param_14
attack_style = 'stab'        # wiki
respawn = 30                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 25, "strength": 25, "defence": 50, "hitpoints": 25, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
poisonous = {"damage": 3}   # wiki — poisons the player on hit
examine = 'Snake! Snaaaaake!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 275     # snake_attack
block_anim = 276      # snake_block
death_anim = 278      # snake_death
death_anim_ticks = 2

drops = {
    "always": [
        {"obj": "obj.village_snake_hide"},   # cache param_46 (= wiki)
    ],
}
