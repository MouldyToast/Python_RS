# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Hellhound."""
template = "melee"
npc_ids = [7877]
max_hit = 13                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = ['demon']                # wiki
elemental_weakness = ("water", 50)   # wiki
stats = {"attack": 105, "strength": 120, "defence": 102, "hitpoints": 150, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 150.0, "category": 'Hellhounds', "masters": ['krystilia', 'vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
examine = 'Hello, nice doggy...'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6562    # dog_update_small_dog_attack
block_anim = 6561     # dog_update_small_dog_ready (idle fallback)

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (elite)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Reward casket (elite)' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.vile_ashes"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 16384,
        "entries": [
            {"obj": "obj.smouldering_stone", "weight": 1, "count": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.arceuus_corpse_hellhound", "num": 1, "den": 40},   # wiki
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 64, "clue": "hard"},   # wiki
    ],
}
