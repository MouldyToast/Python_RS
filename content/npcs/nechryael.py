# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Nechryael."""
template = "melee"
npc_ids = [8, 11]
max_hit = 11                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 15                   # wiki
aggressive = False             # wiki
attributes = ['demon']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 97, "strength": 97, "defence": 105, "hitpoints": 105, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 20, "dcrush": 20, "dmagic": 0, "dlight": 20, "dstandard": 20, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 105.0, "category": 'Nechryael', "masters": ['krystilia', 'vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
examine = 'An evil death demon.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1528    # demons_attack
block_anim = 1531     # demons_parry
death_anim = 1530     # demons_death
death_anim_ticks = 2

# drops VERIFY (scraper): main weight rounded: 'Coins' 10.5/116 -> 10
# drops VERIFY (scraper): main weight rounded: 'Coins' 2.5/116 -> 2
drops = {
    "always": [
        {"obj": "obj.malicious_ashes"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 116,
        "entries": [
            {"obj": "obj.adamant_platelegs", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.rune_2h_sword", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.adamant_kiteshield", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_armoured_boots", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.chaosrune", "weight": 8, "count": 37},   # wiki
            {"obj": "obj.deathrune", "weight": 6, "count": 5},   # wiki
            {"obj": "obj.deathrune", "weight": 6, "count": 10},   # wiki
            {"obj": "obj.lawrune", "weight": 5, "count": "25..35"},   # wiki
            {"obj": "obj.bloodrune", "weight": 4, "count": "15..20"},   # wiki
            {"obj": "obj.limpwurt_seed", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 13, "count": "1000..1499"},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": "1500..2000"},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": "2500..2999"},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": "3000..3500"},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": "500..999"},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 5000},   # wiki
            {"obj": "obj.cert_softclay", "weight": 4, "count": 25, "noted": True},   # wiki
            {"obj": "obj.tuna", "weight": 3, "count": 1},   # wiki
            {"shared": "rareSeed", "weight": 18},   # wiki
            {"shared": "rareDrop", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}
