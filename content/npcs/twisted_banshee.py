# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Twisted Banshee."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [7272]
max_hit = 9                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magical melee'        # wiki
respawn = 15                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("wind", 25)   # wiki
stats = {"attack": 75, "strength": 85, "defence": 50, "hitpoints": 100, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 15, "dslash": 15, "dcrush": 15, "dmagic": 0, "dlight": 15, "dstandard": 15, "dheavy": 15}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 100.0, "category": 'Banshees', "masters": ['turael', 'spria', 'mazchna']}   # wiki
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
            {"obj": "obj.battlestaff", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.adamant_kiteshield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.air_battlestaff", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_mace", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_dagger", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.cosmicrune", "weight": 3, "count": 20},   # wiki
            {"obj": "obj.chaosrune", "weight": 2, "count": 30},   # wiki
            {"obj": "obj.chaosrune", "weight": 1, "count": 17},   # wiki
            {"obj": "obj.firerune", "weight": 1, "count": 35},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 21, "count": 65, "noted": True},   # wiki
            {"obj": "obj.eye_of_newt", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_ore", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 9, "count": 130},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 35},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 260},   # wiki
            {"obj": "obj.swordfish", "weight": 5, "count": 1},   # wiki
            {"shared": "herb", "weight": 34, "count": "1..3"},   # wiki
            {"shared": "rareSeed", "weight": 13},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.mystic_gloves_dark", "num": 1, "den": 256},   # wiki
            {"obj": "obj.airrune", "num": 5, "den": 256, "count": 30},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
    ],
}
