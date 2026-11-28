# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Lizardman shaman."""
template = "ranged"
npc_ids = [6766, 6767, 7744, 7745, 8565]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 4                # wiki attack_speed
attack_style = 'crush, ranged'        # wiki
# max_hit above is first of wiki "31 (Melee), 21 (Ranged)" (multi-style)   VERIFY
respawn = 27                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 120, "strength": 120, "defence": 140, "hitpoints": 150, "magic": 130, "ranged": 120}   # wiki
bonuses = {"attbns": 45, "strbns": 38, "amagic": 0, "mbns": 0, "arange": 45, "rngbns": 38, "dstab": -20, "dslash": 40, "dcrush": 30, "dmagic": 50, "dlight": -10, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 157.5, "category": 'Lizardmen', "masters": ['chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
poisonous = {"damage": 10}   # wiki — poisons the player on hit
xp_bonus = 5.0   # wiki
examine = 'A mystic from a race created during the darker days of Kourend.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7192    # shay_lizard_warrior_attack_melee
block_anim = 7194     # shay_lizard_warrior_defend
death_anim = 7196     # shay_lizard_warrior_death
death_anim_ticks = 3
extra_anims = {'shay_lizard_warrior_attack_ranged': 7193}   # db — review for spec use

# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy kwuarm' rarity='1/{{#expr:1/(5*{{#var:uht}}) round 2'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy cadantine' rarity='1/{{#expr:1/(4*{{#var:uht}}) round 2'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy dwarf weed' rarity='1/{{#expr:1/(4*{{#var:uht}}) round 2'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy lantadyme' rarity='1/{{#expr:1/(3*{{#var:uht}}) round 2'
drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 500,
        "entries": [
            {"obj": "obj.rune_med_helm", "weight": 18, "count": 1},   # wiki
            {"obj": "obj.earth_battlestaff", "weight": 17, "count": 1},   # wiki
            {"obj": "obj.mystic_earth_staff", "weight": 17, "count": 1},   # wiki
            {"obj": "obj.rune_warhammer", "weight": 16, "count": 1},   # wiki
            {"obj": "obj.rune_chainbody", "weight": 12, "count": 1},   # wiki
            {"obj": "obj.red_dragon_vambraces", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.airrune", "weight": 25, "count": "60..80"},   # wiki
            {"obj": "obj.chaosrune", "weight": 25, "count": "40..60"},   # wiki
            {"obj": "obj.deathrune", "weight": 25, "count": "20..30"},   # wiki
            {"obj": "obj.firerune", "weight": 25, "count": "60..80"},   # wiki
            {"obj": "obj.xeric_fabric", "weight": 40, "count": 2},   # wiki
            {"obj": "obj.cert_coal", "weight": 20, "count": "20..25", "noted": True},   # wiki
            {"obj": "obj.cert_iron_ore", "weight": 20, "count": "30..35", "noted": True},   # wiki
            {"obj": "obj.cert_runite_ore", "weight": 8, "count": "3..5", "noted": True},   # wiki
            {"obj": "obj.coins", "weight": 70, "count": "100..6000"},   # wiki
            {"obj": "obj.lizardman_fang", "weight": 40, "count": "10..14"},   # wiki
            {"obj": "obj.potato_chilli+carne", "weight": 30, "count": 2},   # wiki
            {"obj": "obj.xeric_talisman_empty", "weight": 2, "count": 1},   # wiki
            {"shared": "rareDrop", "weight": 20},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 200, "clue": "hard"},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 1200, "clue": "elite"},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
