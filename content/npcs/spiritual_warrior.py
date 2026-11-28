# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Spiritual Warrior."""
template = "melee"
npc_ids = [11290]
max_hit = 20                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'crush'        # wiki
# max_hit above is first of wiki "20, 40 (special)" (multi-style)   VERIFY
respawn = 25                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 200)   # wiki
stats = {"attack": 190, "strength": 190, "defence": 100, "hitpoints": 100, "magic": 50, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 110, "rngbns": 0, "dstab": 100, "dslash": 100, "dcrush": 80, "dmagic": 0, "dlight": 250, "dstandard": 250, "dheavy": 250}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 105.0, "category": 'Spiritual Creatures', "masters": ['krystilia', 'vannaka', 'chaeldar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
examine = 'A dangerous looking spirit.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7045    # dh_sword_update_slash
block_anim = 7055     # dh_sword_update_block
extra_anims = {'dh_sword_update_saradomin_special_spotanim': 7050, 'dh_sword_update_zamorak_special_spotanim': 7051, 'dh_sword_update_smash': 7054, 'dh_sword_update_defend': 7056, 'dh_sword_update_armadyl_special_spotanim': 7062, 'dh_sword_update_saradomin_god_special_spotanim': 7063, 'dh_sword_update_bandos_special_spotanim': 7064, 'dh_sword_update_dragon_spotanim': 7065, 'dh_sword_update_dragon_special_player': 7066}   # db — review for spec use

# drops VERIFY (scraper): main weight rounded: 'Grimy avantoe' 3.125/128 -> 3
# drops VERIFY (scraper): main weight rounded: 'Grimy ranarr weed' 2.5/128 -> 2
# drops VERIFY (scraper): main weight rounded: 'Grimy snapdragon' 2.5/128 -> 2
# drops VERIFY (scraper): main weight rounded: 'Grimy torstol' 1.875/128 -> 2
# drops VERIFY (scraper): main weights sum 129 > modal denominator 128; total widened
drops = {
    "main": {
        "total": 129,
        "entries": [
            {"obj": "obj.airrune", "weight": 2, "count": 150},   # wiki
            {"obj": "obj.chaosrune", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mindrune", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.mudrune", "weight": 7, "count": 15},   # wiki
            {"obj": "obj.naturerune", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.cert_unidentified_avantoe", "weight": 3, "count": 1, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_ranarr", "weight": 2, "count": 1, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_snapdragon", "weight": 2, "count": 1, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_torstol", "weight": 2, "count": 1, "noted": True},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 9, "count": "400..499"},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": "1300..1337"},   # wiki
            {"obj": "obj.2doseprayerrestore", "weight": 9, "count": 1},   # wiki
            {"obj": "obj.1dose2attack", "weight": 11, "count": 1},   # wiki
            {"obj": "obj.1dose2defense", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.1dose2strength", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_chainbody", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.cert_adamantite_bar", "weight": 8, "count": "1..4", "noted": True},   # wiki
            {"obj": "obj.cert_coal", "weight": 8, "count": "1..10", "noted": True},   # wiki
            {"obj": "obj.lobster", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_longsword", "weight": 15, "count": 1},   # wiki
            {"obj": "obj.nihil_shard", "weight": 1, "count": "2..5"},   # wiki
            {"obj": "obj.cactus_potato", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 8, "count": 23, "noted": True},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.ancient_ceremonial_mask", "num": 1, "den": 640},   # wiki
            {"obj": "obj.ancient_ceremonial_top", "num": 1, "den": 640},   # wiki
            {"obj": "obj.ancient_ceremonial_legs", "num": 1, "den": 640},   # wiki
            {"obj": "obj.ancient_ceremonial_gloves", "num": 1, "den": 640},   # wiki
            {"obj": "obj.ancient_ceremonial_boots", "num": 1, "den": 640},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
    ],
}
