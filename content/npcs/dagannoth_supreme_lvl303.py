# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dagannoth Supreme."""
# classification: wiki attack_style override ('ranged')
template = "ranged"
npc_ids = [2265]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 30                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged'        # wiki
respawn = 150                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 35)   # wiki
stats = {"attack": 255, "strength": 255, "defence": 128, "hitpoints": 255, "magic": 255, "ranged": 255}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 10, "dslash": 10, "dcrush": 10, "dmagic": 255, "dlight": 550, "dstandard": 550, "dheavy": 550}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 255.0, "category": 'Bosses, Dagannoth', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
poisonous = {"damage": None}   # wiki — damage unknown   VERIFY
examine = 'The dagannoth king responsible for the death of the Bukalla.'   # wiki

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
            {"obj": "obj.mithril_knife", "weight": 10, "count": "25..50"},   # wiki
            {"obj": "obj.red_dragon_vambraces", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.rune_thrownaxe", "weight": 5, "count": "5..10"},   # wiki
            {"obj": "obj.adamant_dart", "weight": 5, "count": "10..25"},   # wiki
            {"obj": "obj.iron_knife", "weight": 5, "count": "200..500"},   # wiki
            {"obj": "obj.steel_knife", "weight": 5, "count": "50..150"},   # wiki
            {"obj": "obj.viking_sword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.viking_shield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.viking_helmet", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.daganoth_cave_magic_shortbow", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dragon_axe", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.viking_helmet_range", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dagganoth_ranged_body", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dagganoth_ranged_legs", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.ranger_ring", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.steel_arrow", "weight": 5, "count": "50..250"},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_runite", "weight": 5, "count": "2..12"},   # wiki
            {"obj": "obj.iron_arrow", "weight": 4, "count": "200..700"},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": "500..1110"},   # wiki
            {"obj": "obj.bigoysterpearls", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.opal_bolttips", "weight": 5, "count": "10..30"},   # wiki
            {"obj": "obj.shark", "weight": 5, "count": 5},   # wiki
            {"obj": "obj.cert_yew_logs", "weight": 5, "count": "50..150", "noted": True},   # wiki
            {"obj": "obj.unidentified_ranarr", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.cert_maple_logs", "weight": 3, "count": "15..65", "noted": True},   # wiki
            {"obj": "obj.xbows_crossbow_limbs_runite", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.feather", "weight": 1, "count": "250..500"},   # wiki
            {"shared": "rareSeed", "weight": 7},   # wiki
            {"shared": "rareDrop", "weight": 8},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_dagganoth_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.arceuus_corpse_dagannoth", "num": 1, "den": 20},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 42, "clue": "hard"},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 750, "clue": "elite"},   # wiki
        {"obj": "obj.supremepet", "num": 1, "den": 5000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
