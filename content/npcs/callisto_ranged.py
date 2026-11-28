# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Callisto."""
template = "ranged"
npc_ids = [6609]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 4                # wiki attack_speed
attack_style = 'crush, magic, ranged'        # wiki
# max_hit above is first of wiki "55 (Crush), 31 (Ranged), 50 (Special)" (multi-style)   VERIFY
respawn = 11                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 30)   # wiki
stats = {"attack": 350, "strength": 300, "defence": 225, "hitpoints": 1000, "magic": 140, "ranged": 200}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 100, "rngbns": 30, "dstab": 150, "dslash": 130, "dcrush": 125, "dmagic": 0, "dlight": 50, "dstandard": 50, "dheavy": 50}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 1300.0, "category": 'Bears, Bosses', "masters": ['turael', 'spria', 'krystilia', 'mazchna', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 30.0   # wiki
examine = "I wouldn't want to eat his Porridge."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 10012   # npc_callisto_attack_melee01
block_anim = 10011    # npc_callisto_idle01 (idle fallback)
death_anim = 10017    # npc_callisto_death01
attack_sounds = ['synth_6937', 'synth_6873', 'synth_6900', 'synth_6849', 'synth_6890']
death_sounds = ['synth_6885', 'synth_5821', 'synth_5898', 'synth_6959']
extra_anims = {'npc_callisto_attack_ranged01': 10013, 'npc_callisto_attack_magic01': 10014, 'npc_callisto_spawn01': 10016}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
        {"obj": "obj.bones"},   # wiki  VERIFY: cache param_46=big_bones
    ],
    "main": {
        "total": 126,
        "entries": [
            {"obj": "obj.cert_mystic_earth_staff", "weight": 2, "count": 4, "noted": True},   # wiki
            {"obj": "obj.cert_mystic_robe_top", "weight": 2, "count": 4, "noted": True},   # wiki
            {"obj": "obj.cert_mystic_robe_bottom", "weight": 2, "count": 4, "noted": True},   # wiki
            {"obj": "obj.cert_rune_pickaxe", "weight": 8, "count": 5, "noted": True},   # wiki
            {"obj": "obj.cert_rune_2h_sword", "weight": 3, "count": 3, "noted": True},   # wiki
            {"obj": "obj.cert_rune_kiteshield", "weight": 2, "count": 4, "noted": True},   # wiki
            {"obj": "obj.cert_rune_platebody", "weight": 2, "count": 4, "noted": True},   # wiki
            {"obj": "obj.bloodrune", "weight": 7, "count": 500},   # wiki
            {"obj": "obj.deathrune", "weight": 7, "count": 700},   # wiki
            {"obj": "obj.chaosrune", "weight": 7, "count": 900},   # wiki
            {"obj": "obj.soulrune", "weight": 5, "count": 450},   # wiki
            {"obj": "obj.mcannonball", "weight": 4, "count": 600},   # wiki
            {"obj": "obj.cert_uncut_ruby", "weight": 4, "count": 50, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_diamond", "weight": 3, "count": 25, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_dragonstone", "weight": 2, "count": 5, "noted": True},   # wiki
            {"obj": "obj.cert_limpwurt_root", "weight": 5, "count": 100, "noted": True},   # wiki
            {"obj": "obj.cert_magic_logs", "weight": 5, "count": 225, "noted": True},   # wiki
            {"obj": "obj.cert_mahogany_logs", "weight": 6, "count": 600, "noted": True},   # wiki
            {"obj": "obj.cert_dragonhide_red", "weight": 3, "count": 170, "noted": True},   # wiki
            {"obj": "obj.cert_coconut", "weight": 2, "count": 135, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_toadflax", "weight": 1, "count": 100, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_dwarf_weed", "weight": 1, "count": 45, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_ranarr", "weight": 1, "count": 45, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_snapdragon", "weight": 1, "count": 45, "noted": True},   # wiki
            {"obj": "obj.ranarr_seed", "weight": 5, "count": 11},   # wiki
            {"obj": "obj.snapdragon_seed", "weight": 5, "count": 5},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 50000},   # wiki
            {"obj": "obj.cert_dark_crab", "weight": 5, "count": 50, "noted": True},   # wiki
            {"obj": "obj.cert_4dose2restore", "weight": 5, "count": 10, "noted": True},   # wiki
            {"obj": "obj.cert_bucket_supercompost", "weight": 4, "count": 225, "noted": True},   # wiki
            {"obj": "obj.cert_dragon_bones", "weight": 3, "count": 75, "noted": True},   # wiki
            {"obj": "obj.cert_blighted_anglerfish", "weight": 1, "count": 100, "noted": True},   # wiki
            {"obj": "obj.tablet_wildycrabs", "weight": 3, "count": 4},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.wbr_callisto_claws", "num": 1, "den": 196},   # wiki
            {"obj": "obj.dragon_2h_sword", "num": 1, "den": 256},   # wiki
            {"obj": "obj.dragon_pickaxe", "num": 1, "den": 256},   # wiki
            {"obj": "obj.wbr_voidwaker_hilt", "num": 1, "den": 360},   # wiki
            {"obj": "obj.heavy_ring", "num": 1, "den": 512},   # wiki
            {"obj": "obj.blighted_anglerfish", "num": 1, "den": 18, "count": "5..6"},   # wiki
            {"obj": "obj.blighted_karambwan", "num": 1, "den": 18, "count": "5..6"},   # wiki
            {"obj": "obj.blighted_3dose2restore", "num": 1, "den": 18, "count": "3..4"},   # wiki
            {"obj": "obj.blighted_4dose2restore", "num": 1, "den": 18, "count": "3..4"},   # wiki
            {"obj": "obj.2doserangerspotion", "num": 1, "den": 18, "count": "2..3"},   # wiki
            {"obj": "obj.2dose2combat", "num": 1, "den": 18, "count": "2..3"},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 100, "clue": "elite"},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.callisto_pet", "num": 1, "den": 1500},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
