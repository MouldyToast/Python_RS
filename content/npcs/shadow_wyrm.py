# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Shadow Wyrm — spell caster."""
template = "spell_caster"
npc_ids = [10398, 10399]
spell = "fire_wave"          # inferred: wiki max_hit=28        VERIFY
max_hit = 28                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magic, slash'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 50)   # wiki
stats = {"attack": 300, "strength": 180, "defence": 125, "hitpoints": 290, "magic": 160, "ranged": 125}   # wiki
bonuses = {"attbns": 0, "strbns": 30, "amagic": 0, "mbns": 30, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 100, "dcrush": 100, "dmagic": 50, "dlight": 20, "dstandard": 0, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 3520.0, "category": 'Wyrms', "masters": ['chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 10.0   # wiki
examine = 'Is it wyrm in here or is it just me?'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8270    # wyrm_attack_melee
block_anim = 8266     # wyrm_walk (idle fallback)
death_anim = 8272     # wyrm_death
death_anim_ticks = 4
attack_sounds = ['synth_4085']
extra_anims = {'wyrm_attack_magic': 8271}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.wyrm_bones"},   # cache param_46 (= wiki)
    ],
    "pre_roll": [
        {"obj": "obj.dragon_shortsword", "num": 1, "den": 2000},   # wiki
        {"obj": "obj.dragon_harpoon", "num": 1, "den": 2000},   # wiki
        {"obj": "obj.dragon_knife", "num": 1, "den": 2000, "count": "75..150"},   # wiki
        {"obj": "obj.dragon_thrownaxe", "num": 1, "den": 2000, "count": "75..150"},   # wiki
    ],
    "main": {
        "total": 76,
        "entries": [
            {"obj": "obj.adamant_axe", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.red_dragonhide_chaps", "weight": 3, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.adamant_sq_shield", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.adamant_battleaxe", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.adamant_2h_sword", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.earth_battlestaff", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_battleaxe", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.dragon_dagger", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.firerune", "weight": 10, "count": 200, "rolls": 3},   # wiki
            {"obj": "obj.earthrune", "weight": 10, "count": "75..150", "rolls": 3},   # wiki
            {"obj": "obj.soulrune", "weight": 5, "count": "15..20", "rolls": 3},   # wiki
            {"obj": "obj.bloodrune", "weight": 5, "count": "25..30", "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": "950..1450", "rolls": 3},   # wiki
            {"obj": "obj.bass", "weight": 7, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 3, "count": "200..300", "noted": True, "rolls": 3},   # wiki
            {"obj": "obj.rune_arrowheads", "weight": 2, "count": "8..12", "rolls": 3},   # wiki
            {"obj": "obj.adamant_arrowheads", "weight": 2, "count": "8..12", "rolls": 3},   # wiki
            {"shared": "herb", "weight": 4, "count": "1..2"},   # wiki
            {"shared": "rareSeed", "weight": 3},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 10, "den": 256, "clue": "hard"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
