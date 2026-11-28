# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Thermonuclear smoke devil."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [499]
max_hit = 8                    # wiki
attack_rate = 2                # cache param_14
attack_style = 'typeless magical ranged'        # wiki
respawn = 15                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 20)   # wiki
stats = {"attack": 230, "strength": 220, "defence": 360, "hitpoints": 240, "magic": 1, "ranged": 310}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 11, "dslash": 4, "dcrush": 9, "dmagic": 800, "dlight": 900, "dstandard": 900, "dheavy": 900}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 240.0, "category": 'Bosses, Smoke Devils', "masters": ['konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Woah.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3847    # lore_dust_devil_attack
block_anim = 3848     # lore_dust_devil_defend
death_anim = 3849     # lore_dust_devil_death
death_anim_ticks = 5
extra_anims = {'lore_dust_devil_npc_cloud_spotanim': 3857, 'lore_dust_devil_attack_special_01': 11854, 'lore_dust_devil_attack_special_02': 11855}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.ashes"},   # cache param_46 (= wiki)
    ],
    "pre_roll": [
        {"obj": "obj.occult_necklace", "num": 1, "den": 350},   # wiki
        {"obj": "obj.smoke_battlestaff", "num": 1, "den": 512},   # wiki
        {"obj": "obj.dragon_chainbody", "num": 1, "den": 2000},   # wiki
    ],
    "main": {
        "total": 107,
        "entries": [
            {"obj": "obj.rune_dagger", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.rune_chainbody", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.red_dragonhide_body", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_battleaxe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mystic_air_staff", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mystic_fire_staff", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_scimitar", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_knife_p++", "weight": 1, "count": 50},   # wiki
            {"obj": "obj.dragon_scimitar", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.staff_of_zaros", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.smokerune", "weight": 10, "count": 100},   # wiki
            {"obj": "obj.airrune", "weight": 8, "count": 300},   # wiki
            {"obj": "obj.soulrune", "weight": 8, "count": 100},   # wiki
            {"obj": "obj.rune_arrow", "weight": 2, "count": 100},   # wiki
            {"obj": "obj.ugthanki_kebab", "weight": 1, "count": 3},   # wiki
            {"obj": "obj.potato_tuna+sweetcorn", "weight": 3, "count": 3},   # wiki
            {"obj": "obj.sanfew_salve_4_dose", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.4doseprayerrestore", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 2, "count": 300, "noted": True},   # wiki
            {"obj": "obj.cert_molten_glass", "weight": 2, "count": 100, "noted": True},   # wiki
            {"obj": "obj.cert_mithril_bar", "weight": 2, "count": 20, "noted": True},   # wiki
            {"obj": "obj.cert_magic_logs", "weight": 2, "count": 20, "noted": True},   # wiki
            {"obj": "obj.cert_gold_ore", "weight": 2, "count": 200, "noted": True},   # wiki
            {"obj": "obj.cert_diamond", "weight": 1, "count": 10, "noted": True},   # wiki
            {"obj": "obj.coins", "weight": 15, "count": "10000..19999"},   # wiki
            {"obj": "obj.tinderbox", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.fire_talisman", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.cert_desert_goat_horn", "weight": 2, "count": 50, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_toadflax", "weight": 2, "count": 15, "noted": True},   # wiki
            {"obj": "obj.xbows_bolt_tips_onyx", "weight": 2, "count": 12},   # wiki
            {"obj": "obj.snapdragon_seed", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.ranarr_seed", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.cert_grapes", "weight": 1, "count": 100, "noted": True},   # wiki
            {"obj": "obj.magic_tree_seed", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dragonstone_ring", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.crystal_key", "weight": 1, "count": 1},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.cert_raw_shark", "num": 5, "den": 856, "count": 30, "noted": True},   # wiki
            {"obj": "obj.shark_lure", "num": 3, "den": 856, "count": 60},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 96, "clue": "hard"},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 500, "clue": "elite"},   # wiki
        {"obj": "obj.jar_of_smoke", "num": 1, "den": 2000},   # wiki
        {"obj": "obj.smokepet", "num": 1, "den": 3000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}
