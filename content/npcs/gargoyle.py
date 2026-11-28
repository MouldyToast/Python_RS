# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Gargoyle."""
template = "melee"
npc_ids = [412, 413, 1543]
max_hit = 11                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
respawn = 15                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 40)   # wiki
stats = {"attack": 75, "strength": 105, "defence": 107, "hitpoints": 105, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 50, "dslash": 60, "dcrush": -20, "dmagic": 20, "dlight": 20, "dstandard": 20, "dheavy": -20}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"category": 'Gargoyles', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
examine = 'Flies like a rock.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1517    # gargoyle_attack
block_anim = 1519     # gargoyle_parry
death_anim = 1518     # gargoyle_death
death_anim_ticks = 1
extra_anims = {'gargoyle_marble_attack': 7811, 'gargoyle_marble_death': 7812, 'gargoyle_marble_death_smash': 7813, 'gargoyle_marble_defend': 7814, 'gargoyle_marble_attack_ranged': 7815}   # db — review for spec use

drops = {
    "pre_roll": [
        {"obj": "obj.granite_maul", "num": 1, "den": 256},   # wiki
        {"obj": "obj.mystic_robe_top_dark", "num": 1, "den": 512},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.adamant_platelegs", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_2h_sword", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_armoured_boots", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_battleaxe", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_platelegs", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.firerune", "weight": 10, "count": 75},   # wiki
            {"obj": "obj.chaosrune", "weight": 8, "count": 30},   # wiki
            {"obj": "obj.firerune", "weight": 6, "count": 150},   # wiki
            {"obj": "obj.deathrune", "weight": 5, "count": 15},   # wiki
            {"obj": "obj.cert_gold_ore", "weight": 10, "count": "10..20", "noted": True},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 6, "count": 150, "noted": True},   # wiki
            {"obj": "obj.cert_steel_bar", "weight": 6, "count": 15, "noted": True},   # wiki
            {"obj": "obj.cert_gold_bar", "weight": 3, "count": "10..15", "noted": True},   # wiki
            {"obj": "obj.cert_mithril_bar", "weight": 2, "count": 15, "noted": True},   # wiki
            {"obj": "obj.runite_ore", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 28, "count": "400..800"},   # wiki
            {"obj": "obj.coins", "weight": 20, "count": "500..1000"},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 10000},   # wiki
            {"shared": "gem", "weight": 5},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
        {"obj": "obj.slayer_roof_key", "num": 1, "den": 150},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}
