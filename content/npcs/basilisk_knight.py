# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Basilisk Knight."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [9293]
max_hit = 20                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'slash, magic'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 40)   # wiki
stats = {"attack": 186, "strength": 186, "defence": 186, "hitpoints": 300, "magic": 186, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 30, "dslash": 30, "dcrush": -15, "dmagic": 30, "dlight": 20, "dstandard": 20, "dheavy": -15}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 300.0, "category": 'Basilisks', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": True, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'The greater eyes of evil.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1546    # basilisk_attack
block_anim = 1547     # basilisk_defend
death_anim = 8501     # basilisk_knight_death
death_anim_ticks = 6
extra_anims = {'basilisk_death': 1548, 'basilisk_knight_melee': 8499, 'basilisk_knight_magic': 8500}   # db — review for spec use

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (elite)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Reward casket (elite)' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 52,
        "entries": [
            {"obj": "obj.adamant_platelegs", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_kiteshield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_axe", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_battleaxe", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_dagger", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_scimitar", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_spear", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.astralrune", "weight": 6, "count": "15..35"},   # wiki
            {"obj": "obj.naturerune", "weight": 6, "count": "15..30"},   # wiki
            {"obj": "obj.lawrune", "weight": 6, "count": "20..30"},   # wiki
            {"obj": "obj.deathrune", "weight": 3, "count": "10..25"},   # wiki
            {"obj": "obj.bloodrune", "weight": 3, "count": "8..20"},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": "500..2500"},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 1, "count": "1..2", "noted": True},   # wiki
            {"shared": "usefulHerb", "weight": 3},   # wiki
            {"shared": "gem", "weight": 8},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_baby_basilisk_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.mystic_hat_light", "num": 1, "den": 256},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 192, "clue": "hard"},   # wiki
        {"obj": "obj.poh_trophydrop_basilisk", "num": 1, "den": 1000},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.basilisk_jaw", "num": 1, "den": 5000},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}
