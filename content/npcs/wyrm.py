# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Wyrm — spell caster."""
template = "spell_caster"
npc_ids = [8610, 8611]
spell = "fire_wave"          # inferred: cb=97        VERIFY
attack_rate = 4                # wiki attack_speed
attack_style = 'magic, slash'        # wiki
# max_hit above is first of wiki "13 (Magic), 10 (Melee)" (multi-style)   VERIFY
respawn = 15                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 50)   # wiki
stats = {"attack": 85, "strength": 60, "defence": 80, "hitpoints": 120, "magic": 80, "ranged": 80}   # wiki
bonuses = {"attbns": 0, "strbns": 30, "amagic": 0, "mbns": 30, "arange": 0, "rngbns": 0, "dstab": 10, "dslash": 50, "dcrush": 50, "dmagic": 50, "dlight": 20, "dstandard": 20, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 123.0, "category": 'Wyrms', "masters": ['chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 2.5   # wiki
examine = "Don't let it wyrm its way in."   # wiki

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
        {"obj": "obj.dragon_shortsword", "num": 1, "den": 10000},   # wiki
        {"obj": "obj.dragon_harpoon", "num": 1, "den": 10000},   # wiki
        {"obj": "obj.dragon_knife", "num": 1, "den": 10000, "count": "75..150"},   # wiki
        {"obj": "obj.dragon_thrownaxe", "num": 1, "den": 10000, "count": "75..150"},   # wiki
    ],
    "main": {
        "total": 76,
        "entries": [
            {"obj": "obj.adamant_axe", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.red_dragonhide_chaps", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.adamant_sq_shield", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_battleaxe", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_2h_sword", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.earth_battlestaff", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_battleaxe", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dragon_dagger", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.firerune", "weight": 10, "count": 200},   # wiki
            {"obj": "obj.earthrune", "weight": 10, "count": "75..150"},   # wiki
            {"obj": "obj.soulrune", "weight": 5, "count": "15..20"},   # wiki
            {"obj": "obj.bloodrune", "weight": 5, "count": "25..30"},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": "950..1450"},   # wiki
            {"obj": "obj.bass", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 3, "count": "200..300", "noted": True},   # wiki
            {"obj": "obj.rune_arrowheads", "weight": 2, "count": "8..12"},   # wiki
            {"obj": "obj.adamant_arrowheads", "weight": 2, "count": "8..12"},   # wiki
            {"shared": "herb", "weight": 4, "count": "1..2"},   # wiki
            {"shared": "rareSeed", "weight": 3},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 256, "clue": "hard"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}
