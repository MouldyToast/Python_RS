# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dreadborn Araxyte."""
template = "melee"
npc_ids = [13680]
attack_rate = 4                # cache param_14
attack_style = 'crush'        # wiki
# max_hit above is first of wiki "31 (normal), 50 (special attack)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 260, "strength": 260, "defence": 100, "hitpoints": 350, "magic": 100, "ranged": 1}   # wiki
bonuses = {"attbns": 200, "strbns": 10, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 60, "dslash": 30, "dcrush": 0, "dmagic": 10, "dlight": 100, "dstandard": 100, "dheavy": 100}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 4462.5, "category": 'Spiders, Araxytes', "masters": ['turael', 'spria', 'nieve', 'duradel']}   # wiki
poisonous = {"damage": 6}   # wiki — poisons the player on hit
xp_bonus = 27.5   # wiki
examine = 'A very large odd-looking spider.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9140    # npc_araxyte01_attack
block_anim = 9137     # npc_araxyte01_idle (idle fallback)
death_anim = 9141     # npc_araxyte01_death
death_anim_ticks = 4
death_sounds = ['synth_9371', 'synth_9370']

drops = {
    "always": [
        {"obj": "obj.araxyte_venom_sack"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 127,
        "entries": [
            {"obj": "obj.adamant_longsword", "weight": 5, "count": 2, "rolls": 3},   # wiki
            {"obj": "obj.adamant_battleaxe", "weight": 5, "count": 2, "rolls": 3},   # wiki
            {"obj": "obj.rune_dagger", "weight": 3, "count": 2, "rolls": 3},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 2, "count": 2, "rolls": 3},   # wiki
            {"obj": "obj.rune_platelegs", "weight": 2, "count": 2, "rolls": 3},   # wiki
            {"obj": "obj.airrune", "weight": 10, "count": "240..280", "rolls": 3},   # wiki
            {"obj": "obj.waterrune", "weight": 10, "count": "240..280", "rolls": 3},   # wiki
            {"obj": "obj.earthrune", "weight": 10, "count": "240..280", "rolls": 3},   # wiki
            {"obj": "obj.firerune", "weight": 10, "count": "240..280", "rolls": 3},   # wiki
            {"obj": "obj.cosmicrune", "weight": 5, "count": "14..24", "rolls": 3},   # wiki
            {"obj": "obj.chaosrune", "weight": 5, "count": "20..30", "rolls": 3},   # wiki
            {"obj": "obj.naturerune", "weight": 5, "count": "30..40", "rolls": 3},   # wiki
            {"obj": "obj.deathrune", "weight": 5, "count": "40..50", "rolls": 3},   # wiki
            {"obj": "obj.lawrune", "weight": 5, "count": "24..30", "rolls": 3},   # wiki
            {"obj": "obj.bloodrune", "weight": 5, "count": "30..36", "rolls": 3},   # wiki
            {"obj": "obj.soulrune", "weight": 5, "count": "18..24", "rolls": 3},   # wiki
            {"obj": "obj.araxyte_venom_sack", "weight": 5, "count": 4, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": "1600..2400", "rolls": 3},   # wiki
            {"shared": "herb", "weight": 10, "count": 2},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.aranea_boots", "num": 1, "den": 400, "rolls": 3},   # wiki
            {"obj": "obj.poh_araxyte_head", "num": 1, "den": 2000, "rolls": 3},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 192, "clue": "hard"},   # wiki
    ],
}
