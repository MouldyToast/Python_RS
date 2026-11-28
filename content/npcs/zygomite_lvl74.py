# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Zygomite."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [537]
attack_rate = 4                # cache param_14
attack_style = 'magical melee, magical ranged'        # wiki
# max_hit above is first of wiki "7 (Melee), 6 (Ranged)" (multi-style)   VERIFY
respawn = 30                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 40)   # wiki
stats = {"attack": 65, "strength": 65, "defence": 65, "hitpoints": 65, "magic": 65, "ranged": 65}   # wiki
bonuses = {"attbns": 30, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 10, "dslash": 10, "dcrush": 10, "dmagic": 20, "dlight": 20, "dstandard": 20, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 65.0, "category": 'Mutated Zygomites', "masters": ['chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
examine = 'A bouncy fungus.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3326    # zygomite_attack
block_anim = 3325     # zygomite_defend
death_anim = 3327     # zygomite_death
death_anim_ticks = 3

drops = {
    "always": [
        {"obj": "obj.ashes"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 143,
        "entries": [
            {"obj": "obj.steel_axe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.steel_2h_sword", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mithril_full_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.naturerune", "weight": 30, "count": 2},   # wiki
            {"obj": "obj.earthrune", "weight": 5, "count": 15},   # wiki
            {"obj": "obj.unidentified_ranarr", "weight": 6, "count": 2},   # wiki
            {"obj": "obj.unidentified_tarromin", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.unidentified_harralander", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.strawberry_seed", "weight": 11, "count": 4},   # wiki
            {"obj": "obj.potato_seed", "weight": 1, "count": 4},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 24},   # wiki
            {"obj": "obj.coins", "weight": 39, "count": 64},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 120},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 250},   # wiki
            {"obj": "obj.cert_bucket_supercompost", "weight": 6, "count": 1, "noted": True},   # wiki
            {"obj": "obj.clay", "weight": 7, "count": 1},   # wiki
            {"shared": "gem", "weight": 5},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.mushroom_seed", "num": 8, "den": 429},   # wiki
            {"obj": "obj.mortmyremushroom", "num": 8, "den": 429},   # wiki
            {"obj": "obj.slayer_fungicide", "num": 8, "den": 429},   # wiki
        ],
    },
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}
