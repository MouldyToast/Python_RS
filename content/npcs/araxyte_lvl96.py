# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Araxyte."""
template = "melee"
npc_ids = [11175, 13666]
max_hit = 13                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 80, "strength": 125, "defence": 60, "hitpoints": 60, "magic": 60, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 60, "dslash": 30, "dcrush": 20, "dmagic": 20, "dlight": 20, "dstandard": 20, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 60.0, "category": 'Spiders, Araxytes', "masters": ['turael', 'spria', 'nieve', 'duradel']}   # wiki
poisonous = {"damage": None}   # wiki — damage unknown   VERIFY
examine = 'A large odd-looking spider.'   # wiki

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
            {"obj": "obj.adamant_longsword", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.adamant_battleaxe", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.rune_dagger", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_platelegs", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.airrune", "weight": 10, "count": "120..140"},   # wiki
            {"obj": "obj.waterrune", "weight": 10, "count": "120..140"},   # wiki
            {"obj": "obj.earthrune", "weight": 10, "count": "120..140"},   # wiki
            {"obj": "obj.firerune", "weight": 10, "count": "120..140"},   # wiki
            {"obj": "obj.cosmicrune", "weight": 5, "count": "7..12"},   # wiki
            {"obj": "obj.chaosrune", "weight": 5, "count": "10..15"},   # wiki
            {"obj": "obj.naturerune", "weight": 5, "count": "15..20"},   # wiki
            {"obj": "obj.deathrune", "weight": 5, "count": "20..25"},   # wiki
            {"obj": "obj.lawrune", "weight": 5, "count": "12..15"},   # wiki
            {"obj": "obj.bloodrune", "weight": 5, "count": "15..18"},   # wiki
            {"obj": "obj.soulrune", "weight": 5, "count": "9..12"},   # wiki
            {"obj": "obj.araxyte_venom_sack", "weight": 5, "count": 2},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": "800..1200"},   # wiki
            {"shared": "herb", "weight": 10},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.poh_araxyte_head", "num": 1, "den": 2000},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
        {"obj": "obj.aranea_boots", "num": 1, "den": 4000},   # wiki
    ],
}
