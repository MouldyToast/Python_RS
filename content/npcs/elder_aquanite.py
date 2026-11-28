# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Elder aquanite — spell caster."""
template = "spell_caster"
npc_ids = [15502, 15503]
spell = "fire_wave"          # inferred: cb=305        VERIFY
attack_rate = 5                # cache param_14
attack_style = 'magic'        # wiki
# max_hit above is first of wiki "34 (normal), 50 (special attack)" (multi-style)   VERIFY
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 180, "hitpoints": 400, "magic": 330, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 50, "arange": 0, "rngbns": 0, "dstab": 60, "dslash": 80, "dcrush": 80, "dmagic": 140, "dlight": 100, "dstandard": 100, "dheavy": 100}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 4200.0, "category": 'Aquanite', "masters": ['nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100}   # wiki
xp_bonus = 5.0   # wiki
examine = 'Such an alluring light...'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 13644   # slayer_sup_aquanite_attack
block_anim = 13643    # slayer_sup_aquanite_defend
death_anim = 13642    # slayer_sup_aquanite_death
death_anim_ticks = 6
extra_anims = {'slayer_sup_aquanite_special_os': 13645}   # db — review for spec use

# drops VERIFY (scraper): clue (hard): unparseable rarity 'Unknown'
drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 22,
        "entries": [
            {"obj": "obj.coral_umbral_frag", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.coral_pillar_frag", "weight": 1, "count": "1..3", "rolls": 3},   # wiki
            {"obj": "obj.coral_elkhorn_frag", "weight": 1, "count": "2..4", "rolls": 3},   # wiki
            {"obj": "obj.snape_grass_seed", "weight": 1, "count": "1..3", "rolls": 3},   # wiki
            {"obj": "obj.watermelon_seed", "weight": 1, "count": "3..5", "rolls": 3},   # wiki
            {"obj": "obj.pineapple_tree_seed", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.shark_lure", "weight": 1, "count": "3..5", "rolls": 3},   # wiki
            {"obj": "obj.water_battlestaff", "weight": 1, "count": 1, "rolls": 3},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.aquanite_tendon", "num": 1, "den": 750, "rolls": 3},   # wiki
            {"obj": "obj.dragon_cannonball", "num": 1, "den": 128, "count": "9..15", "rolls": 3},   # wiki
            {"obj": "obj.rune_cannonball", "num": 1, "den": 64, "count": "14..22", "rolls": 3},   # wiki
            {"obj": "obj.ranarr_seed", "num": 1, "den": 16, "rolls": 3},   # wiki
            {"obj": "obj.irit_seed", "num": 1, "den": 16, "rolls": 3},   # wiki
            {"obj": "obj.avantoe_seed", "num": 1, "den": 16, "rolls": 3},   # wiki
            {"obj": "obj.kwuarm_seed", "num": 1, "den": 16, "rolls": 3},   # wiki
            {"obj": "obj.cadantine_seed", "num": 1, "den": 16, "rolls": 3},   # wiki
            {"obj": "obj.snape_grass", "num": 1, "den": 13, "count": "1..2", "rolls": 3},   # wiki
            {"obj": "obj.seaweed", "num": 1, "den": 13, "rolls": 3},   # wiki
            {"obj": "obj.uncut_diamond", "num": 1, "den": 42, "rolls": 3},   # wiki
            {"obj": "obj.waterrune", "num": 1, "den": 13, "count": "150..350", "rolls": 3},   # wiki
            {"obj": "obj.coins", "num": 1, "den": 32, "count": "104..188", "rolls": 3},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
