# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Alchemical Hydra — spell caster."""
template = "spell_caster"
npc_ids = [8615, 8616, 8617, 8618, 8619, 8620]
spell = "fire_wave"          # inferred: cb=426        VERIFY
attack_rate = 6                # cache param_14
attack_style = 'ranged, magic'        # wiki
# max_hit above is first of wiki "17x2 (default), 26x2 (empowered)" (multi-style)   VERIFY
respawn = 43                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 50)   # wiki
stats = {"attack": 100, "strength": 100, "defence": 100, "hitpoints": 1100, "magic": 260, "ranged": 260}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 45, "mbns": 20, "arange": 45, "rngbns": 20, "dstab": 75, "dslash": 150, "dcrush": 150, "dmagic": 150, "dlight": 45, "dstandard": 45, "dheavy": 45}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 1320.0, "category": 'Hydras, Bosses', "masters": ['konar']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
poisonous = {"damage": None}   # wiki — damage unknown   VERIFY
xp_bonus = 20.0   # wiki
examine = 'A ferocious Alchemical Hydra!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8236    # hydra_stage_1_attack_magic
block_anim = 8233     # hydra_stage_1_ready (idle fallback)
death_anim = 8237     # hydra_stage_1_death
death_anim_ticks = 3
attack_sounds = ['synth_4103']
death_sounds = ['synth_4095', 'synth_4075', 'synth_4106']
extra_anims = {'hydra_stage_1_attack_special': 8234, 'hydra_stage_1_attack_ranged': 8235, 'hydra_stage_1_switch_attack': 9111}   # db — review for spec use

# drops VERIFY (scraper): pre_roll row skipped, unparseable rarity: "Hydra's eye" rarity='1/{{#expr:180/(1999/2000*1999/2000*999/1000*511/512*511/512) round 1}}'
# drops VERIFY (scraper): pre_roll row skipped, unparseable rarity: "Hydra's fang" rarity='1/{{#expr:180/(1999/2000*1999/2000*999/1000*511/512*511/512) round 1}}'
# drops VERIFY (scraper): pre_roll row skipped, unparseable rarity: "Hydra's heart" rarity='1/{{#expr:180/(1999/2000*1999/2000*999/1000*511/512*511/512) round 1}}'
# drops VERIFY (scraper): pre_roll row skipped, unparseable rarity: 'Hydra tail' rarity='1/{{#expr:512/(1999/2000*1999/2000*999/1000) round 1}}'
# drops VERIFY (scraper): pre_roll row skipped, unparseable rarity: 'Hydra leather' rarity='1/{{#expr:512/(1999/2000*1999/2000*999/1000*511/512) round 1}}'
# drops VERIFY (scraper): pre_roll row skipped, unparseable rarity: "Hydra's claw" rarity='1/{{#expr:1000/(1999/2000*1999/2000) round 1}}'
# drops VERIFY (scraper): pre_roll row skipped, unparseable rarity: 'Dragon knife' rarity='1/{{#expr:2000/(1999/2000) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy avantoe' rarity='1/{{#expr:1/(5*{{#var:herbbase}}) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy kwuarm' rarity='1/{{#expr:1/(5*{{#var:herbbase}}) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy ranarr weed' rarity='1/{{#expr:1/(4*{{#var:herbbase}}) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy snapdragon' rarity='1/{{#expr:1/(4*{{#var:herbbase}}) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy cadantine' rarity='1/{{#expr:1/(4*{{#var:herbbase}}) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy dwarf weed' rarity='1/{{#expr:1/(4*{{#var:herbbase}}) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy lantadyme' rarity='1/{{#expr:1/(3*{{#var:herbbase}}) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy torstol' rarity='1/{{#expr:1/(3*{{#var:herbbase}}) round 1'
# drops VERIFY (scraper): main weight rounded: 'Rune platelegs' 1.5/101 -> 2
# drops VERIFY (scraper): main weight rounded: 'Rune plateskirt' 1.5/101 -> 2
# drops VERIFY (scraper): main weight rounded: 'Coins' 0.5/101 -> 0
# drops VERIFY (scraper): main weight rounded: 'Coins' 9.5/101 -> 10
# drops VERIFY (scraper): main weights sum 109 > modal denominator 101; total widened
drops = {
    "always": [
        {"obj": "obj.hydra_bones", "count": 2},   # cache param_46 (= wiki)
    ],
    "pre_roll": [
        {"obj": "obj.dragon_thrownaxe", "num": 1, "den": 2000, "count": "500..1000"},   # wiki
    ],
    "main": {
        # VERIFY: weights sum 110 > scraper total 109 — total widened. Likely a multi-dropversion merge (duplicate
        # rows dilute each version's rates proportionally; hand-tune if this NPC matters).
        "total": 110,
        "entries": [
            {"obj": "obj.mystic_fire_staff", "weight": 8, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.mystic_water_staff", "weight": 8, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.cert_battlestaff", "weight": 5, "count": "8..12", "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.black_dragonhide_body", "weight": 5, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.dragon_longsword", "weight": 3, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.dragon_med_helm", "weight": 3, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.rune_platebody", "weight": 3, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.dragon_battleaxe", "weight": 2, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.rune_platelegs", "weight": 2, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.rune_plateskirt", "weight": 2, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.mystic_robe_top_light", "weight": 1, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.mystic_robe_bottom_light", "weight": 1, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.chaosrune", "weight": 6, "count": "150..300", "rolls": 2},   # wiki
            {"obj": "obj.deathrune", "weight": 6, "count": "150..300", "rolls": 2},   # wiki
            {"obj": "obj.bloodrune", "weight": 6, "count": "150..300", "rolls": 2},   # wiki
            {"obj": "obj.astralrune", "weight": 6, "count": "150..300", "rolls": 2},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_runite_tipped_dragonstone_enchanted", "weight": 2, "count": "100..120", "rolls": 2},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_runite_tipped_onyx_enchanted", "weight": 1, "count": "35..50", "rolls": 2},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": "5550..25550", "rolls": 2},   # wiki  VERIFY weight clamped 0 -> 1
            {"obj": "obj.coins", "weight": 10, "count": "40000..60000", "rolls": 2},   # wiki
            {"obj": "obj.shark", "weight": 7, "count": "2..4", "rolls": 2},   # wiki
            {"obj": "obj.3doserangerspotion", "weight": 7, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.3dose2restore", "weight": 7, "count": 2, "rolls": 2},   # wiki
            {"obj": "obj.cert_dragon_bones", "weight": 6, "count": 30, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.crystal_key", "weight": 1, "count": 1, "rolls": 2},   # wiki
            {"shared": "rareDrop", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 100, "clue": "hard"},   # wiki
        {"obj": "obj.poh_alchemical_hydra_head", "num": 1, "den": 256},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 256, "clue": "elite"},   # wiki
        {"obj": "obj.jar_of_chemicals", "num": 1, "den": 2000},   # wiki
        {"obj": "obj.hydrapet", "num": 1, "den": 3000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}
