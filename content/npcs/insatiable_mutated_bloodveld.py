# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Insatiable mutated Bloodveld."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [7398]
max_hit = 20                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magical melee'        # wiki
aggressive = False             # wiki
attributes = ['demon']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 250, "strength": 190, "defence": 130, "hitpoints": 410, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 4100.0, "category": 'Bloodveld', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "I wouldn't want to get near that tongue."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1552    # bloodveld_attack
block_anim = 1550     # bloodveld_defend
death_anim = 1553     # bloodveld_death
death_anim_ticks = 1
extra_anims = {'bloodveld_attack_move': 8651}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.vile_ashes"},   # cache param_46 (= wiki)
        {"obj": "obj.arceuus_corpse_bloodveld"},   # wiki  VERIFY: cache param_46=vile_ashes
        {"obj": "obj.prif_crystal_shard", "count": "6..10"},   # wiki  VERIFY: cache param_46=vile_ashes
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.black_med_helm", "weight": 5, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.mithril_axe", "weight": 5, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.mithril_battleaxe", "weight": 6, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.mithril_platebody", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.adamant_knife", "weight": 3, "count": 2, "rolls": 3},   # wiki
            {"obj": "obj.adamant_chainbody", "weight": 3, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.mithril_full_helm", "weight": 8, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.adamant_longsword", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.adamant_scimitar", "weight": 3, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.black_armoured_boots", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_dagger", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_battleaxe", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.airrune", "weight": 7, "count": 105, "rolls": 3},   # wiki
            {"obj": "obj.firerune", "weight": 9, "count": 75, "rolls": 3},   # wiki
            {"obj": "obj.bloodrune", "weight": 13, "count": 30, "rolls": 3},   # wiki
            {"obj": "obj.bloodrune", "weight": 10, "count": 7, "rolls": 3},   # wiki
            {"obj": "obj.soulrune", "weight": 7, "count": 4, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 350, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 11, "rolls": 3},   # wiki
            {"obj": "obj.bow_string", "weight": 4, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.gold_ore", "weight": 7, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.meat_pie", "weight": 5, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.mithril_bar", "weight": 5, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.strung_ruby_amulet", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"shared": "rareDrop", "weight": 3},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 10, "den": 128, "clue": "hard"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
