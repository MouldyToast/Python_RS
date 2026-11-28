# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Screaming twisted banshee."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [7391]
max_hit = 12                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magical melee'        # wiki
aggressive = False             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("wind", 40)   # wiki
stats = {"attack": 103, "strength": 110, "defence": 80, "hitpoints": 220, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 25, "dslash": 25, "dcrush": 25, "dmagic": 0, "dlight": 25, "dstandard": 25, "dheavy": 25}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 2200.0, "category": 'Banshees', "masters": ['turael', 'spria', 'mazchna']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A tortured, twisted and screaming soul.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7547    # screaming_banshee_attack
block_anim = 7546     # screaming_banshee_defend
death_anim = 7548     # screaming_banshee_death
death_anim_ticks = 2

drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.battlestaff", "weight": 5, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.adamant_kiteshield", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.air_battlestaff", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.adamant_mace", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_dagger", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.cosmicrune", "weight": 3, "count": 20, "rolls": 3},   # wiki
            {"obj": "obj.chaosrune", "weight": 2, "count": 30, "rolls": 3},   # wiki
            {"obj": "obj.chaosrune", "weight": 1, "count": 17, "rolls": 3},   # wiki
            {"obj": "obj.firerune", "weight": 1, "count": 35, "rolls": 3},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 21, "count": 65, "noted": True, "rolls": 3},   # wiki
            {"obj": "obj.eye_of_newt", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.mithril_ore", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 9, "count": 130, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 35, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 260, "rolls": 3},   # wiki
            {"obj": "obj.swordfish", "weight": 5, "count": 1, "rolls": 3},   # wiki
            {"shared": "herb", "weight": 34, "count": "1..3"},   # wiki
            {"shared": "rareSeed", "weight": 13},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.mystic_gloves_dark", "num": 1, "den": 256, "rolls": 3},   # wiki
            {"obj": "obj.airrune", "num": 5, "den": 256, "count": 30, "rolls": 3},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 10, "den": 128, "clue": "hard"},   # wiki
    ],
}
