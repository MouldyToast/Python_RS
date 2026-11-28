# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Smoke devil."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [498]
max_hit = 20                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'magical ranged'        # wiki
respawn = 7                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 30)   # wiki
stats = {"attack": 140, "strength": 130, "defence": 275, "hitpoints": 185, "magic": 1, "ranged": 195}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 600, "dlight": 44, "dstandard": 44, "dheavy": 44}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 185.0, "category": 'Smoke Devils', "masters": ['konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Stay away from smoke, kids.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3847    # lore_dust_devil_attack
block_anim = 3848     # lore_dust_devil_defend
death_anim = 3849     # lore_dust_devil_death
death_anim_ticks = 5
extra_anims = {'lore_dust_devil_npc_cloud_spotanim': 3857, 'lore_dust_devil_attack_special_01': 11854, 'lore_dust_devil_attack_special_02': 11855}   # db — review for spec use

# drops VERIFY (scraper): shared herb: unparseable access rate ''
drops = {
    "always": [
        {"obj": "obj.ashes"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.adamant_battleaxe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_dagger", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.air_battlestaff", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.black_dragon_vambraces", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.fire_battlestaff", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mithril_plateskirt", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_chainbody", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.red_dragonhide_body", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.smokerune", "weight": 11, "count": 15},   # wiki
            {"obj": "obj.smokerune", "weight": 5, "count": 40},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_runite", "weight": 5, "count": 15},   # wiki
            {"obj": "obj.firerune", "weight": 4, "count": 37},   # wiki
            {"obj": "obj.airrune", "weight": 4, "count": 37},   # wiki
            {"obj": "obj.soulrune", "weight": 4, "count": 10},   # wiki
            {"obj": "obj.firerune", "weight": 2, "count": 150},   # wiki
            {"obj": "obj.rune_arrow", "weight": 2, "count": 24},   # wiki
            {"obj": "obj.coins", "weight": 12, "count": 750},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 80},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 300},   # wiki
            {"obj": "obj.shark", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.steel_bar", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.cert_magic_logs", "weight": 3, "count": 5, "noted": True},   # wiki
            {"obj": "obj.cert_coal", "weight": 3, "count": 15, "noted": True},   # wiki
            {"obj": "obj.adamantite_bar", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.xbows_crossbow_string", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.ugthanki_kebab", "weight": 2, "count": 3},   # wiki
            {"shared": "herb", "weight": 18, "count": "1..2"},   # wiki
            {"shared": "rareDrop", "weight": 4},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.occult_necklace", "num": 1, "den": 512},   # wiki
            {"obj": "obj.dragon_chainbody", "num": 1, "den": 32768},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 750, "clue": "elite"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}
