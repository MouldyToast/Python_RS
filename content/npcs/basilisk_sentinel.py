# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Basilisk Sentinel — spell caster."""
template = "spell_caster"
npc_ids = [9258]
spell = "fire_wave"          # inferred: cb=358        VERIFY
attack_rate = 4                # cache param_14
attack_style = 'magic, melee'        # wiki
# max_hit above is first of wiki "28 (normal), 74+ (special attack)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 40)   # wiki
stats = {"attack": 274, "strength": 274, "defence": 274, "hitpoints": 520, "magic": 274, "ranged": 1}   # wiki
bonuses = {"attbns": 12, "strbns": 0, "amagic": 0, "mbns": 12, "arange": 0, "rngbns": 0, "dstab": 50, "dslash": 50, "dcrush": 10, "dmagic": 50, "dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 5590.0, "category": 'Basilisks', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 7.5   # wiki
examine = "Even phoenix tears won't help here."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1546    # basilisk_attack
block_anim = 1547     # basilisk_defend
death_anim = 8501     # basilisk_knight_death
death_anim_ticks = 6
extra_anims = {'basilisk_death': 1548, 'basilisk_knight_melee': 8499, 'basilisk_knight_magic': 8500}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 52,
        "entries": [
            {"obj": "obj.adamant_platelegs", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.adamant_kiteshield", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_axe", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_battleaxe", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_dagger", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_scimitar", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_spear", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.astralrune", "weight": 6, "count": "15..35", "rolls": 3},   # wiki
            {"obj": "obj.naturerune", "weight": 6, "count": "15..30", "rolls": 3},   # wiki
            {"obj": "obj.lawrune", "weight": 6, "count": "20..30", "rolls": 3},   # wiki
            {"obj": "obj.deathrune", "weight": 3, "count": "10..25", "rolls": 3},   # wiki
            {"obj": "obj.bloodrune", "weight": 3, "count": "8..20", "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": "500..2498", "rolls": 3},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 1, "count": "1..2", "noted": True, "rolls": 3},   # wiki
            {"shared": "usefulHerb", "weight": 3},   # wiki
            {"shared": "gem", "weight": 8},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_baby_basilisk_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 10, "den": 192, "clue": "hard"},   # wiki
        {"obj": "obj.mystic_hat_light", "num": 1, "den": 256},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.poh_trophydrop_basilisk", "num": 1, "den": 1000},   # wiki
        {"obj": "obj.basilisk_jaw", "num": 1, "den": 1000},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
