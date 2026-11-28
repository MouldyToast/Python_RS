# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dagannoth Prime — spell caster."""
template = "spell_caster"
npc_ids = [2266]
spell = "fire_wave"          # inferred: wiki max_hit=50        VERIFY
max_hit = 50                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magic'        # wiki
respawn = 150                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 35)   # wiki
stats = {"attack": 255, "strength": 255, "defence": 255, "hitpoints": 255, "magic": 255, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 255, "dslash": 255, "dcrush": 255, "dmagic": 255, "dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 331.4, "category": 'Bosses, Dagannoth', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
xp_bonus = 30.0   # wiki
examine = 'A legendary dagannoth king, rumoured to fly on the North winds.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2854    # dagannoth_meganoth_attack_mage
block_anim = 2852     # dagannoth_meganoth_defend
death_anim = 2856     # dagannoth_meganoth_death
death_anim_ticks = 4
extra_anims = {'dagannoth_meganoth_attack_melee': 2853, 'dagannoth_meganoth_attack_range': 2855}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.dagannoth_king_bones"},   # cache param_46 (= wiki)
        {"obj": "obj.dagganoth_hide"},   # wiki  VERIFY: cache param_46=dagannoth_king_bones
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.earth_battlestaff", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.water_battlestaff", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.air_battlestaff", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.cert_battlestaff", "weight": 1, "count": "1..10", "noted": True},   # wiki
            {"obj": "obj.viking_sword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.viking_shield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.viking_helmet", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mud_battlestaff", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dragon_axe", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.viking_helmet_magic", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dagganoth_mage_body", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dagganoth_mage_legs", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.seer_ring", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.airrune", "weight": 6, "count": "100..200"},   # wiki
            {"obj": "obj.earthrune", "weight": 5, "count": "50..100"},   # wiki
            {"obj": "obj.bloodrune", "weight": 2, "count": "25..75"},   # wiki
            {"obj": "obj.lawrune", "weight": 2, "count": "10..75"},   # wiki
            {"obj": "obj.naturerune", "weight": 2, "count": "25..75"},   # wiki
            {"obj": "obj.mudrune", "weight": 2, "count": "25..75"},   # wiki
            {"obj": "obj.deathrune", "weight": 2, "count": "25..85"},   # wiki
            {"obj": "obj.cert_earth_talisman", "weight": 10, "count": "25..75", "noted": True},   # wiki
            {"obj": "obj.cert_air_talisman", "weight": 7, "count": "25..75", "noted": True},   # wiki
            {"obj": "obj.cert_water_talisman", "weight": 7, "count": "1..76", "noted": True},   # wiki
            {"obj": "obj.shark", "weight": 10, "count": 5},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": "500..1109"},   # wiki
            {"obj": "obj.bigoysterpearls", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 5, "count": 150, "noted": True},   # wiki
            {"obj": "obj.unidentified_ranarr", "weight": 5, "count": 1},   # wiki
            {"shared": "rareSeed", "weight": 7},   # wiki
            {"shared": "rareDrop", "weight": 8},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_dagganoth_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.arceuus_corpse_dagannoth", "num": 1, "den": 20},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 42, "clue": "hard"},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 750, "clue": "elite"},   # wiki
        {"obj": "obj.primepet", "num": 1, "den": 5000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
