# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Mutated Bloodveld."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [7276]
max_hit = 12                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magical melee'        # wiki
respawn = 15                   # wiki
aggressive = False             # wiki
attributes = ['demon']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 110, "strength": 115, "defence": 30, "hitpoints": 170, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 170.0, "category": 'Bloodveld', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
examine = 'The twisted tongue of evil.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1552    # bloodveld_attack
block_anim = 1550     # bloodveld_defend
death_anim = 1553     # bloodveld_death
death_anim_ticks = 1
extra_anims = {'bloodveld_attack_move': 8651}   # db — review for spec use

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (elite)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Reward casket (elite)' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.vile_ashes"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.mithril_full_helm", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.mithril_battleaxe", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.black_med_helm", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.mithril_axe", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.adamant_knife", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.adamant_chainbody", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.adamant_scimitar", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mithril_platebody", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.black_armoured_boots", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_longsword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_dagger", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_battleaxe", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.airrune", "weight": 7, "count": 105},   # wiki
            {"obj": "obj.firerune", "weight": 9, "count": 75},   # wiki
            {"obj": "obj.bloodrune", "weight": 13, "count": 30},   # wiki
            {"obj": "obj.bloodrune", "weight": 10, "count": 7},   # wiki
            {"obj": "obj.soulrune", "weight": 7, "count": 10},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 350},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 11},   # wiki
            {"obj": "obj.bow_string", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.gold_ore", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.meat_pie", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.mithril_bar", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.strung_ruby_amulet", "weight": 2, "count": 1},   # wiki
            {"shared": "rareDrop", "weight": 3},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.arceuus_corpse_bloodveld", "num": 1, "den": 20},   # wiki
        {"obj": "obj.prif_crystal_shard", "num": 1, "den": 24, "count": "3..5"},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}
