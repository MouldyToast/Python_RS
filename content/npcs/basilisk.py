# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Basilisk."""
template = "melee"
npc_ids = [417, 418, 9283, 9284, 9285, 9286]
max_hit = 5                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
respawn = 15                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 40)   # wiki
stats = {"attack": 30, "strength": 45, "defence": 75, "hitpoints": 75, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 20, "dcrush": 0, "dmagic": 20, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 75.0, "category": 'Basilisks', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
examine = 'The eyes of evil.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1546    # basilisk_attack
block_anim = 1547     # basilisk_defend
death_anim = 1548     # basilisk_death
death_anim_ticks = 2
extra_anims = {'basilisk_knight_melee': 8499, 'basilisk_knight_magic': 8500, 'basilisk_knight_death': 8501}   # db — review for spec use

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (elite)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Reward casket (elite)' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.mithril_axe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mithril_spear", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.steel_battleaxe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.adamant_full_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_kiteshield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_dagger", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.waterrune", "weight": 8, "count": 75},   # wiki
            {"obj": "obj.naturerune", "weight": 5, "count": 15},   # wiki
            {"obj": "obj.lawrune", "weight": 3, "count": 3},   # wiki
            {"obj": "obj.naturerune", "weight": 1, "count": 37},   # wiki
            {"obj": "obj.adamantite_ore", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 29, "count": 44},   # wiki
            {"obj": "obj.coins", "weight": 17, "count": 200},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 132},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 11},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 440},   # wiki
            {"shared": "herb", "weight": 35},   # wiki
            {"shared": "gem", "weight": 5},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.mystic_hat_light", "num": 1, "den": 512},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_baby_basilisk_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.poh_trophydrop_basilisk", "num": 1, "den": 2000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}
