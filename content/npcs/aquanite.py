# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Aquanite — spell caster."""
template = "spell_caster"
npc_ids = [15497, 15498]
spell = "wind_wave"          # inferred: wiki max_hit=18        VERIFY
max_hit = 18                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'magic'        # wiki
respawn = 15                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 70, "hitpoints": 180, "magic": 170, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 50, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 60, "dslash": 80, "dcrush": 80, "dmagic": 140, "dlight": 100, "dstandard": 100, "dheavy": 100}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 180.0, "category": 'Aquanite', "masters": ['Nieve', 'Duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
examine = 'It has a light on its forehead. What a pretty light... So shiny!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 13637   # slayer_aquanite_attack
block_anim = 13636    # slayer_aquanite_defend
death_anim = 13635    # slayer_aquanite_death
death_anim_ticks = 6
extra_anims = {'slayer_aquanite_special': 13638, 'slayer_aquanite_special_os': 13639}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "pre_roll": [
        {"obj": "obj.aquanite_tendon", "num": 1, "den": 3500},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.waterrune", "weight": 10, "count": "150..350"},   # wiki
            {"obj": "obj.rune_cannonball", "weight": 2, "count": "14..22"},   # wiki
            {"obj": "obj.dragon_cannonball", "weight": 1, "count": "9..15"},   # wiki
            {"obj": "obj.ranarr_seed", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.irit_seed", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.avantoe_seed", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.kwuarm_seed", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.cadantine_seed", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.snape_grass_seed", "weight": 6, "count": "1..2"},   # wiki
            {"obj": "obj.watermelon_seed", "weight": 6, "count": "3..5"},   # wiki
            {"obj": "obj.pineapple_tree_seed", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.coral_elkhorn_frag", "weight": 6, "count": "2..4"},   # wiki
            {"obj": "obj.coral_pillar_frag", "weight": 6, "count": "1..3"},   # wiki
            {"obj": "obj.coral_umbral_frag", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.snape_grass", "weight": 10, "count": "1..2"},   # wiki
            {"obj": "obj.seaweed", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.shark_lure", "weight": 6, "count": "3..5"},   # wiki
            {"obj": "obj.water_battlestaff", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 4, "count": "100..200"},   # wiki
            {"obj": "obj.uncut_diamond", "weight": 3, "count": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 125, "clue": "hard"},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
