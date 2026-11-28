# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Turoth."""
template = "melee"
npc_ids = [430]
max_hit = 9                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 15                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 53, "strength": 83, "defence": 83, "hitpoints": 76, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 20, "dcrush": 20, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 76.0, "category": 'Turoth', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": True, "burn": False}   # wiki
examine = "It's one small leg short!"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1595    # turoth_attack
block_anim = 1596     # turoth_defend
death_anim = 1597     # turoth_death
death_anim_ticks = 1

# drops VERIFY (scraper): shared herb: unparseable access rate ''
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.steel_platelegs", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.mithril_axe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mithril_kiteshield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_full_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_dagger", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.lawrune", "weight": 6, "count": 3},   # wiki
            {"obj": "obj.naturerune", "weight": 5, "count": 15},   # wiki
            {"obj": "obj.naturerune", "weight": 1, "count": 37},   # wiki
            {"obj": "obj.limpwurt_root", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 29, "count": 44},   # wiki
            {"obj": "obj.coins", "weight": 12, "count": 132},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 440},   # wiki
            {"shared": "herb", "weight": 31, "count": "1..3"},   # wiki
            {"shared": "rareSeed", "weight": 18},   # wiki
            {"shared": "gem", "weight": 5},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.leafbladed_sword", "num": 1, "den": 500},   # wiki
            {"obj": "obj.mystic_robe_bottom_light", "num": 1, "den": 512},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}
