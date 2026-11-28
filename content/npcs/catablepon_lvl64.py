# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Catablepon."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [2475]
max_hit = 6                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab, magic'        # wiki
respawn = 20                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 55, "strength": 50, "defence": 50, "hitpoints": 70, "magic": 45, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 50, "dslash": 40, "dcrush": 30, "dmagic": 30, "dlight": 50, "dstandard": 50, "dheavy": 50}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 70.0, "category": 'Catablepon', "masters": ['mazchna']}   # wiki
examine = "Big... Cow-like... But cows don't have serpent tails!"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4271    # catpon_attack
block_anim = 4273     # catpon_parry
death_anim = 4270     # catpon_death
death_anim_ticks = 2
extra_anims = {'catpon_attack_breath': 4272}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 101,
        "entries": [
            {"obj": "obj.adamant_med_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.firerune", "weight": 7, "count": 15},   # wiki
            {"obj": "obj.waterrune", "weight": 6, "count": 7},   # wiki
            {"obj": "obj.chaosrune", "weight": 1, "count": 7},   # wiki
            {"obj": "obj.lawrune", "weight": 4, "count": 2},   # wiki
            {"obj": "obj.cosmicrune", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.mithril_arrow", "weight": 4, "count": "5..14"},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 5, "count": 15, "noted": True},   # wiki
            {"obj": "obj.eye_of_newt", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.cert_coal", "weight": 2, "count": "3..7", "noted": True},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": 15},   # wiki
            {"obj": "obj.coins", "weight": 12, "count": 44},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": "5..104"},   # wiki
            {"obj": "obj.trout", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.torch_unlit", "weight": 9, "count": 1},   # wiki
            {"obj": "obj.sos_half_sceptre1", "weight": 3, "count": 1},   # wiki
            {"shared": "herb", "weight": 3},   # wiki
            {"shared": "seed", "weight": 1},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 101, "clue": "medium"},   # wiki
    ],
}
