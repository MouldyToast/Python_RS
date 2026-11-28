# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Marble gargoyle."""
template = "ranged"
npc_ids = [7407, 7408]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 4                # wiki attack_speed
attack_style = 'slash, ranged, magic (special)'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 40)   # wiki
stats = {"attack": 230, "strength": 250, "defence": 190, "hitpoints": 270, "magic": 1, "ranged": 220}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 20, "dstab": 50, "dslash": 50, "dcrush": 0, "dmagic": 50, "dlight": 50, "dstandard": 50, "dheavy": 50}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 2768.0, "category": 'Gargoyles', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 2.5   # wiki
examine = 'Am I losing my marbles?'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7811    # gargoyle_marble_attack
block_anim = 7814     # gargoyle_marble_defend
death_anim = 7812     # gargoyle_marble_death
death_anim_ticks = 2
extra_anims = {'gargoyle_marble_death_smash': 7813, 'gargoyle_marble_attack_ranged': 7815}   # db — review for spec use

drops = {
    "pre_roll": [
        {"obj": "obj.granite_maul", "num": 1, "den": 256},   # wiki
        {"obj": "obj.mystic_robe_top_dark", "num": 1, "den": 512},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.adamant_platelegs", "weight": 4, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 3, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_2h_sword", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.adamant_armoured_boots", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_battleaxe", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_platelegs", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.firerune", "weight": 10, "count": 75, "rolls": 3},   # wiki
            {"obj": "obj.chaosrune", "weight": 8, "count": 30, "rolls": 3},   # wiki
            {"obj": "obj.firerune", "weight": 6, "count": 150, "rolls": 3},   # wiki
            {"obj": "obj.deathrune", "weight": 5, "count": 15, "rolls": 3},   # wiki
            {"obj": "obj.cert_gold_ore", "weight": 10, "count": "10..20", "noted": True, "rolls": 3},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 6, "count": 150, "noted": True, "rolls": 3},   # wiki
            {"obj": "obj.cert_steel_bar", "weight": 6, "count": 15, "noted": True, "rolls": 3},   # wiki
            {"obj": "obj.cert_gold_bar", "weight": 3, "count": "10..15", "noted": True, "rolls": 3},   # wiki
            {"obj": "obj.cert_mithril_bar", "weight": 2, "count": 15, "noted": True, "rolls": 3},   # wiki
            {"obj": "obj.runite_ore", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 28, "count": "400..800", "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 20, "count": "500..1000", "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 10000, "rolls": 3},   # wiki
            {"shared": "gem", "weight": 5},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 10, "den": 128, "clue": "hard"},   # wiki
        {"obj": "obj.slayer_roof_key", "num": 1, "den": 150},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
