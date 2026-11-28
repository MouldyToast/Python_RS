# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Hellhound."""
template = "melee"
npc_ids = [104, 105, 7256]
max_hit = 11                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 89                   # wiki
aggressive = True             # wiki
attributes = ['demon']                # wiki
elemental_weakness = ("water", 50)   # wiki
stats = {"attack": 105, "strength": 104, "defence": 102, "hitpoints": 116, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 116.0, "category": 'Hellhounds', "masters": ['krystilia', 'vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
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
        "total": 50,
        "entries": [
            {"obj": "obj.deathrune", "weight": 6, "count": 10},   # wiki
            {"obj": "obj.deathrune", "weight": 3, "count": 20},   # wiki
            {"obj": "obj.deathrune", "weight": 1, "count": 50},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.smouldering_stone", "num": 1, "den": 32768},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.arceuus_corpse_hellhound", "num": 1, "den": 40},   # wiki
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 64, "clue": "hard"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
