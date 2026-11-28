# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Giant Mole."""
template = "melee"
npc_ids = [5779]
max_hit = 21                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 16                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 50)   # wiki
stats = {"attack": 200, "strength": 200, "defence": 200, "hitpoints": 200, "magic": 200, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 60, "dslash": 80, "dcrush": 100, "dmagic": 80, "dlight": 60, "dstandard": 60, "dheavy": 60}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 215.0, "category": 'Bosses', "masters": ['konar', 'nieve', 'duradel']}   # wiki
xp_bonus = 7.5   # wiki
examine = 'Holy Mole-y!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3312    # mole_attack
block_anim = 3311     # mole_defend
death_anim = 3310     # mole_death
death_anim_ticks = 2

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
        {"obj": "obj.mole_claw"},   # wiki  VERIFY: cache param_46=big_bones
        {"obj": "obj.mole_skin", "count": "1..3"},   # wiki  VERIFY: cache param_46=big_bones
    ],
    "main": {
        "total": 131,
        "entries": [
            {"obj": "obj.adamant_longsword", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.mithril_platebody", "weight": 9, "count": 1},   # wiki
            {"obj": "obj.amulet_of_strength", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.mithril_axe", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.mithril_battleaxe", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.airrune", "weight": 20, "count": 105},   # wiki
            {"obj": "obj.bloodrune", "weight": 19, "count": 15},   # wiki
            {"obj": "obj.firerune", "weight": 11, "count": 105},   # wiki
            {"obj": "obj.iron_arrow", "weight": 10, "count": 690},   # wiki
            {"obj": "obj.lawrune", "weight": 5, "count": 15},   # wiki
            {"obj": "obj.deathrune", "weight": 3, "count": 50},   # wiki
            {"obj": "obj.cert_yew_logs", "weight": 10, "count": 100, "noted": True},   # wiki
            {"obj": "obj.shark", "weight": 4, "count": 4},   # wiki
            {"obj": "obj.mithril_bar", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.ranarr_seed", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.cert_iron_ore", "weight": 2, "count": 100, "noted": True},   # wiki
            {"obj": "obj.bigoysterpearls", "weight": 1, "count": 1},   # wiki
            {"shared": "rareDrop", "weight": 4},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.immaculate_mole_skin", "num": 1, "den": 50},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 500, "clue": "elite"},   # wiki
        {"obj": "obj.molepet", "num": 1, "den": 3000},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
