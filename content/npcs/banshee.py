# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Banshee."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [414]
max_hit = 2                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magical melee'        # wiki
# max_hit above is first of wiki "2, 6 (without Earmuffs)" (multi-style)   VERIFY
respawn = 15                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("wind", 30)   # wiki
stats = {"attack": 22, "strength": 15, "defence": 22, "hitpoints": 22, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 5, "dslash": 5, "dcrush": 5, "dmagic": 0, "dlight": 5, "dstandard": 5, "dheavy": 5}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 22.0, "category": 'Banshees', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = 'A tortured screaming soul.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1523    # banshee_attack
block_anim = 1525     # banshee_parry
death_anim = 1524     # banshee_death
death_anim_ticks = 2

drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.iron_mace", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.iron_dagger", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.iron_kiteshield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.airrune", "weight": 3, "count": 3},   # wiki
            {"obj": "obj.cosmicrune", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.chaosrune", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.firerune", "weight": 1, "count": 7},   # wiki
            {"obj": "obj.chaosrune", "weight": 1, "count": 7},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 22, "count": 13, "noted": True},   # wiki
            {"obj": "obj.iron_ore", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 13},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 26},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 35},   # wiki
            {"obj": "obj.fishing_bait", "weight": 22, "count": 15},   # wiki
            {"obj": "obj.fishing_bait", "weight": 5, "count": 7},   # wiki
            {"obj": "obj.eye_of_newt", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 34},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.mystic_gloves_dark", "num": 1, "den": 512},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 128, "clue": "easy"},   # wiki
    ],
}
