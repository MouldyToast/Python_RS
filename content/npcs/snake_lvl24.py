# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Snake."""
template = "melee"
npc_ids = [5244]
max_hit = 10                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 15, "strength": 25, "defence": 10, "hitpoints": 36, "magic": 10, "ranged": 1}   # wiki
bonuses = {"attbns": 100, "strbns": 100, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
poisonous = {"damage": 2}   # wiki — poisons the player on hit
examine = "It's a camouflaged jungle snake."   # wiki

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.rag_snake_bone", "num": 1, "den": 4},   # wiki
    ],
}
