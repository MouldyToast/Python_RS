# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Spindel."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [11998]
attack_rate = 4                # wiki attack_speed
attack_style = 'stab, magic, ranged'        # wiki
# max_hit above is first of wiki "14 (Melee), 31 (Ranged), 24 (Magic)" (multi-style)   VERIFY
respawn = 9                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 25)   # wiki
stats = {"attack": 200, "strength": 130, "defence": 225, "hitpoints": 515, "magic": 235, "ranged": 286}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 70, "dslash": 70, "dcrush": 10, "dmagic": 205, "dlight": 103, "dstandard": 103, "dheavy": 103}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 541.0, "category": 'Spiders, Bosses', "masters": ['turael', 'spria', 'krystilia', 'konar', 'nieve', 'duradel', 'kuradal']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 5.0   # wiki
examine = "I wonder if it's venomous..."   # wiki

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
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.dark_crab", "weight": 5, "count": 8},   # wiki
            {"obj": "obj.4dose2restore", "weight": 5, "count": 3},   # wiki
            {"obj": "obj.rune_knife", "weight": 5, "count": 30},   # wiki
            {"obj": "obj.rune_pickaxe", "weight": 12, "count": 1},   # wiki
            {"obj": "obj.rune_2h_sword", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.chaosrune", "weight": 7, "count": 180},   # wiki
            {"obj": "obj.bloodrune", "weight": 7, "count": 150},   # wiki
            {"obj": "obj.deathrune", "weight": 7, "count": 220},   # wiki
            {"obj": "obj.mcannonball", "weight": 4, "count": 200},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_adamantite_tipped_diamond_enchanted", "weight": 5, "count": 60},   # wiki
            {"obj": "obj.cert_uncut_diamond", "weight": 8, "count": 7, "noted": True},   # wiki
            {"obj": "obj.cert_gold_ore", "weight": 6, "count": 180, "noted": True},   # wiki
            {"obj": "obj.cert_magic_logs", "weight": 5, "count": 60, "noted": True},   # wiki
            {"obj": "obj.cert_limpwurt_root", "weight": 5, "count": 18, "noted": True},   # wiki
            {"obj": "obj.xbows_bolt_tips_onyx", "weight": 5, "count": 35},   # wiki
            {"obj": "obj.cert_red_spiders_eggs", "weight": 3, "count": 250, "noted": True},   # wiki
            {"obj": "obj.uncut_dragonstone", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.cert_uncut_ruby", "weight": 1, "count": 14, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_snapdragon", "weight": 1, "count": 40, "noted": True},   # wiki
            {"obj": "obj.cert_unicorn_horn", "weight": 1, "count": 60, "noted": True},   # wiki
            {"obj": "obj.coins", "weight": 21, "count": 14000},   # wiki
            {"obj": "obj.cert_bucket_supercompost", "weight": 4, "count": 60, "noted": True},   # wiki
            {"obj": "obj.cert_antidote++4", "weight": 3, "count": 6, "noted": True},   # wiki
            {"obj": "obj.wilderness_fishing_bait", "weight": 1, "count": 200},   # wiki
            {"obj": "obj.magic_tree_seed", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.palm_tree_seed", "weight": 1, "count": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.dragon_2h_sword", "num": 1, "den": 358},   # wiki
            {"obj": "obj.dragon_pickaxe", "num": 1, "den": 358},   # wiki
            {"obj": "obj.wbr_venenatis_fang", "num": 1, "den": 618},   # wiki
            {"obj": "obj.sharp_ring", "num": 1, "den": 716},   # wiki
            {"obj": "obj.wbr_voidwaker_gem", "num": 1, "den": 912},   # wiki
            {"obj": "obj.blighted_anglerfish", "num": 5, "den": 54, "count": "5..6"},   # wiki
            {"obj": "obj.blighted_karambwan", "num": 5, "den": 54, "count": "5..6"},   # wiki
            {"obj": "obj.blighted_3dose2restore", "num": 5, "den": 54, "count": "3..4"},   # wiki
            {"obj": "obj.blighted_4dose2restore", "num": 5, "den": 54, "count": "3..4"},   # wiki
            {"obj": "obj.2doserangerspotion", "num": 5, "den": 54, "count": "2..3"},   # wiki
            {"obj": "obj.2dose2combat", "num": 5, "den": 54, "count": "2..3"},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.macro_triffidfruit", "num": 1, "den": 5},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 100, "clue": "elite"},   # wiki
        {"obj": "obj.venenatis_pet", "num": 1, "den": 2800},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
