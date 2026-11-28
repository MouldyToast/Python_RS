# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Kurask."""
template = "melee"
npc_ids = [410, 411]
max_hit = 11                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 15                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 67, "strength": 105, "defence": 105, "hitpoints": 97, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 20, "dcrush": 20, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 97.0, "category": 'Kurask', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": True, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Large, heavy, with sharp things attached to its head.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1512    # kursk_attack
block_anim = 1514     # kursk_parry
death_anim = 1513     # kursk_death
death_anim_ticks = 2

# drops VERIFY (scraper): shared herb: unparseable access rate ''
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 124,
        "entries": [
            {"obj": "obj.mithril_kiteshield", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_longsword", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.adamant_platebody", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_axe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.naturerune", "weight": 10, "count": 10},   # wiki
            {"obj": "obj.naturerune", "weight": 7, "count": 15},   # wiki
            {"obj": "obj.naturerune", "weight": 4, "count": 30},   # wiki
            {"obj": "obj.limpwurt_seed", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 16, "count": "2000..3000"},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 10000},   # wiki
            {"obj": "obj.cert_flax", "weight": 6, "count": 100, "noted": True},   # wiki
            {"obj": "obj.cert_white_berries", "weight": 6, "count": 12, "noted": True},   # wiki
            {"obj": "obj.cert_papaya", "weight": 4, "count": 10, "noted": True},   # wiki
            {"obj": "obj.cert_coconut", "weight": 4, "count": 10, "noted": True},   # wiki
            {"obj": "obj.cert_big_bones", "weight": 5, "count": 20, "noted": True},   # wiki
            {"shared": "herb", "weight": 18},   # wiki
            {"shared": "rareSeed", "weight": 15},   # wiki
            {"shared": "gem", "weight": 6},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.leafbladed_sword", "num": 1, "den": 384},   # wiki
            {"obj": "obj.mystic_robe_top_light", "num": 1, "den": 512},   # wiki
            {"obj": "obj.leafbladed_battleaxe", "num": 1, "den": 1026},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.prif_crystal_shard", "num": 1, "den": 24, "count": "3..5"},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
        {"obj": "obj.poh_trophydrop_kurask", "num": 1, "den": 3000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}
