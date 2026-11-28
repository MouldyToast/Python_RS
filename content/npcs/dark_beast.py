# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dark beast."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [4005, 7250]
attack_rate = 4                # wiki attack_speed
attack_style = 'crush, magic'        # wiki
# max_hit above is first of wiki "17 (melee), 8 (magic)" (multi-style)   VERIFY
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 60)   # wiki
stats = {"attack": 140, "strength": 160, "defence": 120, "hitpoints": 220, "magic": 160, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 30, "dslash": 40, "dcrush": 100, "dmagic": 90, "dlight": 100, "dstandard": 100, "dheavy": 100}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 225.4, "category": 'Dark Beasts', "masters": ['konar', 'nieve', 'duradel']}   # wiki
xp_bonus = 2.5   # wiki
examine = 'From a darker dimension.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2731    # dark_beast_update_attack
block_anim = 2732     # dark_beast_update_defend
death_anim = 2733     # dark_beast_update_death
death_anim_ticks = 7

# drops VERIFY (scraper): shared herb: unparseable access rate ''
# drops VERIFY (scraper): shared herb: unparseable access rate ''
drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "pre_roll": [
        {"obj": "obj.darkbow", "num": 1, "den": 512},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.black_battleaxe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.adamant_sq_shield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_chainbody", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_2h_sword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_battleaxe", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.deathrune", "weight": 8, "count": 20},   # wiki
            {"obj": "obj.chaosrune", "weight": 7, "count": 30},   # wiki
            {"obj": "obj.bloodrune", "weight": 4, "count": 15},   # wiki
            {"obj": "obj.coins", "weight": 40, "count": 152},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": 64},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": 95},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 220},   # wiki
            {"obj": "obj.shark", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.cert_adamantite_bar", "weight": 2, "count": 3, "noted": True},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 1, "count": 5, "noted": True},   # wiki
            {"obj": "obj.death_talisman", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.cert_runite_ore", "weight": 1, "count": 1, "noted": True},   # wiki
            {"obj": "obj.shark", "weight": 1, "count": 2},   # wiki
            {"shared": "herb", "weight": 19},   # wiki
            {"shared": "herb", "weight": 5},   # wiki
            {"shared": "rareSeed", "weight": 3},   # wiki
            {"shared": "rareDrop", "weight": 3},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.prif_crystal_shard", "num": 1, "den": 24, "count": "3..5"},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 1200, "clue": "elite"},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}
