# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Blood Reaver — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [11293]
spell = "fire_wave"          # inferred: wiki max_hit=20        VERIFY
max_hit = 20                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'magic'        # wiki
respawn = 25                   # wiki
aggressive = False             # wiki
attributes = ['demon']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 100, "hitpoints": 125, "magic": 190, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 80, "dcrush": 120, "dmagic": 300, "dlight": 55, "dstandard": 55, "dheavy": 55}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
examine = 'A strange and twisted demon.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9194    # blood_reaver_attack
block_anim = 9196     # blood_reaver_defend
death_anim = 9192     # blood_reaver_death
death_anim_ticks = 3

# drops VERIFY (scraper): main weight rounded: 'Grimy avantoe' 3.125/128 -> 3
# drops VERIFY (scraper): main weight rounded: 'Grimy ranarr weed' 2.5/128 -> 2
# drops VERIFY (scraper): main weight rounded: 'Grimy snapdragon' 2.5/128 -> 2
# drops VERIFY (scraper): main weight rounded: 'Grimy torstol' 1.875/128 -> 2
drops = {
    "always": [
        {"obj": "obj.malicious_ashes"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.airrune", "weight": 2, "count": 150},   # wiki
            {"obj": "obj.airrune", "weight": 7, "count": 250},   # wiki
            {"obj": "obj.astralrune", "weight": 15, "count": 25},   # wiki
            {"obj": "obj.bloodrune", "weight": 2, "count": 15},   # wiki
            {"obj": "obj.chaosrune", "weight": 3, "count": 15},   # wiki
            {"obj": "obj.mindrune", "weight": 4, "count": 20},   # wiki
            {"obj": "obj.mudrune", "weight": 7, "count": 15},   # wiki
            {"obj": "obj.naturerune", "weight": 4, "count": 15},   # wiki
            {"obj": "obj.unidentified_avantoe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.unidentified_ranarr", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.unidentified_snapdragon", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.unidentified_torstol", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 9, "count": 500},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": "1300..1337"},   # wiki
            {"obj": "obj.1dose1magic", "weight": 11, "count": 1},   # wiki
            {"obj": "obj.1dose2defense", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.2doseprayerrestore", "weight": 9, "count": 1},   # wiki
            {"obj": "obj.cert_adamantite_bar", "weight": 8, "count": "1..4", "noted": True},   # wiki
            {"obj": "obj.blood_essence_inactive", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.cert_coal", "weight": 8, "count": "1..10", "noted": True},   # wiki
            {"obj": "obj.nihil_shard", "weight": 1, "count": "2..7"},   # wiki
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
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 112, "clue": "hard"},   # wiki
    ],
}
