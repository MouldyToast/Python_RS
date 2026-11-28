# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Venenatis."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [6610]
attack_rate = 4                # wiki attack_speed
attack_style = 'stab, magic, ranged'        # wiki
# max_hit above is first of wiki "21 (Melee), 35 (Ranged), 30 (Magic)" (multi-style)   VERIFY
respawn = 10                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 40)   # wiki
stats = {"attack": 300, "strength": 200, "defence": 321, "hitpoints": 850, "magic": 300, "ranged": 350}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 100, "dslash": 100, "dcrush": 10, "dmagic": 300, "dlight": 150, "dstandard": 150, "dheavy": 150}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 956.2, "category": 'Spiders, Bosses', "masters": ['turael', 'spria', 'krystilia', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 12.5   # wiki
examine = "That'll get your arachnophobia going..."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9991    # npc_venenatis_melee_01
block_anim = 9986     # npc_venenatis_idle_01 (idle fallback)
death_anim = 9992     # npc_venenatis_death_01
death_anim_ticks = 5
attack_sounds = ['synth_6983', 'synth_6949', 'synth_6877', 'synth_6951', 'synth_6915']
death_sounds = ['synth_6957', 'synth_6887']
extra_anims = {'npc_venenatis_ranged_01': 9989, 'npc_venenatis_magic_01': 9990, 'npc_venenatis_spawn_01': 9993}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # wiki
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 126,
        "entries": [
            {"obj": "obj.cert_mystic_air_staff", "weight": 2, "count": 4, "noted": True},   # wiki
            {"obj": "obj.cert_rune_pickaxe", "weight": 8, "count": 5, "noted": True},   # wiki
            {"obj": "obj.rune_dart", "weight": 3, "count": 150},   # wiki
            {"obj": "obj.rune_knife", "weight": 5, "count": 150},   # wiki
            {"obj": "obj.cert_rune_platelegs", "weight": 2, "count": 4, "noted": True},   # wiki
            {"obj": "obj.cert_rune_sq_shield", "weight": 2, "count": 4, "noted": True},   # wiki
            {"obj": "obj.cert_dragon_dagger", "weight": 2, "count": 6, "noted": True},   # wiki
            {"obj": "obj.chaosrune", "weight": 7, "count": 500},   # wiki
            {"obj": "obj.deathrune", "weight": 7, "count": 700},   # wiki
            {"obj": "obj.bloodrune", "weight": 7, "count": 900},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_adamantite_tipped_diamond_enchanted", "weight": 5, "count": 300},   # wiki
            {"obj": "obj.mcannonball", "weight": 4, "count": 600},   # wiki
            {"obj": "obj.cert_uncut_ruby", "weight": 1, "count": 50, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_diamond", "weight": 8, "count": 25, "noted": True},   # wiki
            {"obj": "obj.cert_gold_ore", "weight": 6, "count": 675, "noted": True},   # wiki
            {"obj": "obj.xbows_bolt_tips_onyx", "weight": 5, "count": 150},   # wiki
            {"obj": "obj.cert_magic_logs", "weight": 5, "count": 225, "noted": True},   # wiki
            {"obj": "obj.cert_limpwurt_root", "weight": 5, "count": 100, "noted": True},   # wiki
            {"obj": "obj.cert_red_spiders_eggs", "weight": 3, "count": 500, "noted": True},   # wiki
            {"obj": "obj.cert_unicorn_horn", "weight": 1, "count": 225, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_dragonstone", "weight": 2, "count": 5, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_ranarr", "weight": 1, "count": 45, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_snapdragon", "weight": 1, "count": 100, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_toadflax", "weight": 1, "count": 45, "noted": True},   # wiki
            {"obj": "obj.cert_battlestaff", "weight": 2, "count": 12, "noted": True},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 50000},   # wiki
            {"obj": "obj.cert_bucket_supercompost", "weight": 4, "count": 225, "noted": True},   # wiki
            {"obj": "obj.cert_antidote++4", "weight": 3, "count": 20, "noted": True},   # wiki
            {"obj": "obj.cert_4dose2restore", "weight": 5, "count": 10, "noted": True},   # wiki
            {"obj": "obj.cert_dark_crab", "weight": 5, "count": 50, "noted": True},   # wiki
            {"obj": "obj.cert_blighted_anglerfish", "weight": 1, "count": 100, "noted": True},   # wiki
            {"obj": "obj.tablet_wildycrabs", "weight": 3, "count": 4},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.wbr_venenatis_fang", "num": 1, "den": 196},   # wiki
            {"obj": "obj.dragon_2h_sword", "num": 1, "den": 256},   # wiki
            {"obj": "obj.dragon_pickaxe", "num": 1, "den": 256},   # wiki
            {"obj": "obj.wbr_voidwaker_gem", "num": 1, "den": 360},   # wiki
            {"obj": "obj.sharp_ring", "num": 1, "den": 512},   # wiki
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
        {"obj": "obj.macro_triffidfruit", "num": 1, "den": 5},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 100, "clue": "elite"},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.venenatis_pet", "num": 1, "den": 1500},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
