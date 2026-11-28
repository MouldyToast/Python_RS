# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Sergeant Steelwill — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [2217]
spell = "earth_blast"          # inferred: wiki max_hit=15        VERIFY
max_hit = 15                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 80, "strength": 50, "defence": 150, "hitpoints": 127, "magic": 150, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 6, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 127.0, "category": 'Goblins', "masters": ['turael', 'spria']}   # wiki
examine = 'A battle-honed goblin.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6154    # slice_surface_goblin_sergent_attack
block_anim = 6155     # slice_surface_goblin_sergent_defend
death_anim = 6156     # slice_surface_goblin_sergent_death
death_anim_ticks = 4

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 127,
        "entries": [
            {"obj": "obj.steel_arrow", "weight": 7, "count": "95..100"},   # wiki
            {"obj": "obj.steel_dart", "weight": 8, "count": "95..100"},   # wiki
            {"obj": "obj.naturerune", "weight": 8, "count": "15..20"},   # wiki
            {"obj": "obj.cosmicrune", "weight": 8, "count": "25..30"},   # wiki
            {"obj": "obj.shark", "weight": 8, "count": 2},   # wiki
            {"obj": "obj.potato_chilli+carne", "weight": 8, "count": 3},   # wiki
            {"obj": "obj.coins", "weight": 66, "count": "1400..1500"},   # wiki
            {"obj": "obj.cert_limpwurt_root", "weight": 8, "count": 5, "noted": True},   # wiki
            {"obj": "obj.3dosecombat", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.3dose2strength", "weight": 2, "count": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.bandos_chestplate", "num": 1, "den": 16256},   # wiki
            {"obj": "obj.bandos_skirt", "num": 1, "den": 16256},   # wiki
            {"obj": "obj.bandos_boots", "num": 1, "den": 16256},   # wiki
            {"obj": "obj.coins", "num": 125, "den": 16256, "count": "1400..1500"},   # wiki
            {"obj": "obj.godwars_godsword_blade1", "num": 1, "den": 1524},   # wiki
            {"obj": "obj.godwars_godsword_blade2", "num": 1, "den": 1524},   # wiki
            {"obj": "obj.godwars_godsword_blade3", "num": 1, "den": 1524},   # wiki
            {"obj": "obj.coins", "num": 9, "den": 1524, "count": "1400..1500"},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.beer", "num": 1, "den": 6},   # wiki
        {"obj": "obj.nex_frozen_key_bandos", "num": 1, "den": 20},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
        {"obj": "obj.champions_challenge_goblin", "num": 1, "den": 5000},   # wiki
    ],
}
