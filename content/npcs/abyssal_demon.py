# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Abyssal demon."""
template = "melee"
npc_ids = [415, 416, 7241, 11239]
max_hit = 8                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 12                   # wiki
aggressive = False             # wiki
attributes = ['demon']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 97, "strength": 67, "defence": 135, "hitpoints": 150, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 20, "dcrush": 20, "dmagic": 0, "dlight": 20, "dstandard": 20, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 150.0, "category": 'Abyssal Demons', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel', 'krystilia']}   # wiki
examine = 'A denizen of the Abyss!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1537    # abyssal_attack
block_anim = 2182     # abyssal_leech_defend
death_anim = 1538     # abyssal_death
death_anim_ticks = 2
extra_anims = {'abyssal_leech_attack': 2181, 'abyssal_leech_death': 2183, 'abyssal_pyramid_ranged_attack': 2186, 'abyssal_pyramid_attack': 2187, 'abyssal_pyramid_defend': 2188, 'abyssal_pyramid_death': 2189, 'abyssal_walker_attack': 2192, 'abyssal_walker_defend': 2193, 'abyssal_walker_death': 2194, 'abyssal_dagger_block': 3295, 'abyssal_bludgeon_crush': 3298, 'abyssal_bludgeon_special_attack': 3299, 'abyssal_dagger_special': 3300, 'abyssal_dagger_special_spotanim': 4520, 'abyssal_spawn_death': 4521, 'abyssal_spawn_attack': 4522, 'abyssal_spawn_defend': 4523, 'abyssal_spawn_idle': 4524, 'abyssal_spawn_walk': 4525, 'abyssal_spawn_projanim': 4526, 'abyssal_tentacle_attack': 7109, 'abyssal_miasma_spotanim': 7115, 'abyssal_scion_spawn': 7123, 'abyssal_scion_attack_melee': 7126, 'abyssal_scion_attack_ranged': 7127, 'abyssal_scion_defend': 7128, 'abyssal_scion_death': 7129}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.abyssal_ashes"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.black_sword", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.steel_battleaxe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.black_axe", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.mithril_kiteshield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_chainbody", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.airrune", "weight": 8, "count": 50},   # wiki
            {"obj": "obj.chaosrune", "weight": 7, "count": 10},   # wiki
            {"obj": "obj.bloodrune", "weight": 4, "count": 7},   # wiki
            {"obj": "obj.lawrune", "weight": 1, "count": 3},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 5, "count": 60, "noted": True},   # wiki
            {"obj": "obj.adamantite_bar", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 35, "count": 132},   # wiki
            {"obj": "obj.coins", "weight": 9, "count": 220},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 30},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": 44},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 460},   # wiki
            {"obj": "obj.lobster", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.cosmic_talisman", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.chaos_talisman", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.3dose1defense", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 19},   # wiki
            {"shared": "rareDrop", "weight": 2},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.abyssal_whip", "num": 1, "den": 512},   # wiki
            {"obj": "obj.abyssal_dagger", "num": 1, "den": 32000},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.arceuus_corpse_abyssal", "num": 1, "den": 25},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 1200, "clue": "elite"},   # wiki
        {"obj": "obj.poh_trophydrop_abyssaldemon", "num": 1, "den": 6000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}
