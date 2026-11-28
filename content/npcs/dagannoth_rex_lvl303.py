# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dagannoth Rex."""
template = "melee"
npc_ids = [2267]
max_hit = 26                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
respawn = 150                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 35)   # wiki
stats = {"attack": 255, "strength": 255, "defence": 255, "hitpoints": 255, "magic": 0, "ranged": 255}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 255, "dslash": 255, "dcrush": 255, "dmagic": 10, "dlight": 255, "dstandard": 255, "dheavy": 255}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 331.4, "category": 'Bosses, Dagannoth', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
xp_bonus = 30.0   # wiki
examine = 'Firstborn of the legendary dagannoth kings.'   # wiki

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
            {"obj": "obj.steel_kiteshield", "weight": 17, "count": 1},   # wiki
            {"obj": "obj.mithril_warhammer", "weight": 11, "count": 1},   # wiki
            {"obj": "obj.adamant_axe", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.steel_platebody", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.mithril_pickaxe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.adamant_platebody", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.viking_sword", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.dragon_axe", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_axe", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.viking_shield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.viking_helmet", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_2h_sword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.ring_of_life", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dagganoth_melee_body", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dagganoth_melee_legs", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.berzerker_ring", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.warrior_ring", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.2dose1antidragon", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.2doseprayerrestore", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.2dosestatrestore", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.2dose2attack", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.2dose2strength", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.2dose2defense", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.2dosepotionofzamorak", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.cert_mithril_ore", "weight": 10, "count": 25, "noted": True},   # wiki
            {"obj": "obj.adamantite_bar", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.cert_coal", "weight": 2, "count": 100, "noted": True},   # wiki
            {"obj": "obj.cert_iron_ore", "weight": 1, "count": 150, "noted": True},   # wiki
            {"obj": "obj.cert_steel_bar", "weight": 1, "count": "15..30", "noted": True},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": "100..1209"},   # wiki
            {"obj": "obj.unidentified_ranarr", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.bass", "weight": 7, "count": 5},   # wiki
            {"obj": "obj.swordfish", "weight": 4, "count": 5},   # wiki
            {"obj": "obj.shark", "weight": 1, "count": 5},   # wiki
            {"shared": "rareDrop", "weight": 8},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_dagganoth_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.arceuus_corpse_dagannoth", "num": 1, "den": 20},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 42, "clue": "hard"},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 750, "clue": "elite"},   # wiki
        {"obj": "obj.rexpet", "num": 1, "den": 5000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
