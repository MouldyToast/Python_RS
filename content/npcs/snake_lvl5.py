# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Snake."""
template = "melee"
npc_ids = [2845, 3544, 12084, 13002, 14916]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 30                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 4, "strength": 5, "defence": 3, "hitpoints": 6, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A slithering serpent.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 275     # snake_attack
block_anim = 276      # snake_block
death_anim = 278      # snake_death
death_anim_ticks = 2

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.rag_snake_bone", "num": 1, "den": 4},   # wiki
    ],
}
