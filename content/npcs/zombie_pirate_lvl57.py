# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Zombie pirate."""
template = "melee"
npc_ids = [563, 564, 565, 566, 567, 568, 569, 570, 571, 572, 573, 574, 575, 576, 577, 578, 579, 580, 581, 582, 583, 584, 585, 586, 587, 588, 589, 590, 591, 592, 593, 594, 595, 596, 597, 598, 599, 613, 614, 615, 616, 617, 618]
max_hit = 6                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 49, "strength": 50, "defence": 50, "hitpoints": 52, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 52.0, "category": 'Zombies', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = 'Aaaarg, me hearty!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5647    # brain_zombie_pirate_wanderers_attack
block_anim = 5648     # brain_zombie_pirate_wanderers_defend
death_anim = 5649     # brain_zombie_pirate_wanderers_death
death_anim_ticks = 4

# drops VERIFY (scraper): main weights sum 129 > modal denominator 128; total widened
drops = {
    "always": [
        {"obj": "obj.bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 129,
        "entries": [
            {"obj": "obj.xbows_crossbow_bolts_steel", "weight": 3, "count": "2..12"},   # wiki
            {"obj": "obj.mithril_dagger", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.pirate_bandana_eyepatch_blue", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.pirate_bandana_eyepatch_red", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.eye_patch", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_scimitar", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.waterrune", "weight": 1, "count": 23},   # wiki
            {"obj": "obj.bodyrune", "weight": 2, "count": 6},   # wiki
            {"obj": "obj.chaosrune", "weight": 1, "count": 7},   # wiki
            {"obj": "obj.cosmicrune", "weight": 3, "count": 5},   # wiki
            {"obj": "obj.lawrune", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 30},   # wiki
            {"obj": "obj.coins", "weight": 21, "count": 38},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 46},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": 55},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 60},   # wiki
            {"obj": "obj.fishing_bait", "weight": 22, "count": 10},   # wiki
            {"obj": "obj.deal_rusty_scimitar", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.fever_rum", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 30},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_zombie_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.champions_challenge_zombie", "num": 1, "den": 5000},   # wiki
    ],
}
