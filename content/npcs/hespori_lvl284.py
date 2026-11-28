# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Hespori — spell caster."""
template = "spell_caster"
npc_ids = [8583]
spell = "fire_wave"          # inferred: cb=284        VERIFY
attack_rate = 6                # cache param_14
attack_style = 'ranged, magic'        # wiki
# max_hit above is first of wiki "8x2 (Ranged), 14 (Magic), 40+ (special)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 100)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 120, "hitpoints": 300, "magic": 126, "ranged": 150}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 150, "mbns": 0, "arange": 150, "rngbns": 0, "dstab": 60, "dslash": 20, "dcrush": 60, "dmagic": 80, "dlight": 80, "dstandard": 80, "dheavy": 80}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
poisonous = {"damage": 4}   # wiki — poisons the player on hit
examine = 'A big angry plant.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8224    # hespori_attack_ranged
block_anim = 8222     # hespori_ready (idle fallback)
death_anim = 8225     # hespori_death
death_anim_ticks = 5
attack_sounds = ['synth_9886', 'synth_9882']
death_sounds = ['synth_9887', 'synth_4064']
extra_anims = {'hespori_spawn': 8221, 'hespori_attack_special': 8223, 'hespori_seed_proj': 11918}   # db — review for spec use

drops = {
    "pre_roll": [
        {"obj": "obj.bottomless_compost_bucket", "num": 1, "den": 35},   # wiki
    ],
    "main": {
        "total": 80,
        "entries": [
            {"obj": "obj.watermelon_seed", "weight": 2, "count": "10..20"},   # wiki
            {"obj": "obj.snape_grass_seed", "weight": 2, "count": "6..16"},   # wiki
            {"obj": "obj.white_lily_seed", "weight": 5, "count": "8..18"},   # wiki
            {"obj": "obj.limpwurt_seed", "weight": 2, "count": "6..14"},   # wiki
            {"obj": "obj.wildblood_hop_seed", "weight": 2, "count": "10..20"},   # wiki
            {"obj": "obj.whiteberry_bush_seed", "weight": 2, "count": "10..16"},   # wiki
            {"obj": "obj.poisonivy_bush_seed", "weight": 2, "count": "8..16"},   # wiki
            {"obj": "obj.irit_seed", "weight": 3, "count": "2..8"},   # wiki
            {"obj": "obj.avantoe_seed", "weight": 3, "count": "2..5"},   # wiki
            {"obj": "obj.kwuarm_seed", "weight": 3, "count": "2..5"},   # wiki
            {"obj": "obj.toadflax_seed", "weight": 3, "count": "2..5"},   # wiki
            {"obj": "obj.cadantine_seed", "weight": 3, "count": "2..5"},   # wiki
            {"obj": "obj.lantadyme_seed", "weight": 3, "count": "2..5"},   # wiki
            {"obj": "obj.dwarf_weed_seed", "weight": 3, "count": "2..5"},   # wiki
            {"obj": "obj.ranarr_seed", "weight": 2, "count": "1..2"},   # wiki
            {"obj": "obj.snapdragon_seed", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.torstol_seed", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.maple_seed", "weight": 4, "count": "2..4"},   # wiki
            {"obj": "obj.willow_seed", "weight": 3, "count": "2..5"},   # wiki
            {"obj": "obj.yew_seed", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.magic_tree_seed", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.pineapple_tree_seed", "weight": 3, "count": "3..6"},   # wiki
            {"obj": "obj.papaya_tree_seed", "weight": 3, "count": "1..3"},   # wiki
            {"obj": "obj.palm_tree_seed", "weight": 3, "count": "1..3"},   # wiki
            {"obj": "obj.dragonfruit_tree_seed", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.teak_seed", "weight": 4, "count": "2..5"},   # wiki
            {"obj": "obj.mahogany_seed", "weight": 3, "count": "1..3"},   # wiki
            {"obj": "obj.cactus_seed", "weight": 2, "count": "4..14"},   # wiki
            {"obj": "obj.potato_cactus_seed", "weight": 2, "count": "4..14"},   # wiki
            {"obj": "obj.celastrus_tree_seed", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.spirit_tree_seed", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.redwood_tree_seed", "weight": 1, "count": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.attas_seed", "num": 1, "den": 3, "count": "1..2"},   # wiki
            {"obj": "obj.iasor_seed", "num": 1, "den": 3, "count": "1..2"},   # wiki
            {"obj": "obj.kronos_seed", "num": 1, "den": 3, "count": "1..2"},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.skillpetfarming", "num": 1, "den": 5375},   # wiki
    ],
}
