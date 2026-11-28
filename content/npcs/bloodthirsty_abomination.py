# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bloodthirsty abomination."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [12572]
attack_rate = 4                # wiki attack_speed
attack_style = 'magical melee'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 230, "strength": 195, "defence": 142, "hitpoints": 130, "magic": 230, "ranged": 1}   # wiki
slayer = {"category": 'Cave Horrors', "masters": ['chaeldar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
examine = 'An extremely dangerous, emaciated ape like creature with beady red eyes.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4234    # harmless_island_jungle_horror_attack
block_anim = 4232     # harmless_island_jungle_horror_block
death_anim = 4233     # harmless_island_jungle_horror_death
death_anim_ticks = 3
extra_anims = {'harmless_island_jungle_horror_attackb': 4235}   # db — review for spec use

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (hard)' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
        {"obj": "obj.arceuus_corpse_horror"},   # wiki  VERIFY: cache param_46=big_bones
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.mithril_axe", "weight": 3, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_dagger", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.adamant_full_helm", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.mithril_kiteshield", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.naturerune", "weight": 6, "count": 6, "rolls": 9},   # wiki
            {"obj": "obj.naturerune", "weight": 5, "count": 4, "rolls": 9},   # wiki
            {"obj": "obj.naturerune", "weight": 1, "count": 3, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 28, "count": 44, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 12, "count": 132, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 440, "rolls": 9},   # wiki
            {"obj": "obj.limpwurt_root", "weight": 7, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.cert_teak_logs", "weight": 7, "count": 4, "noted": True, "rolls": 9},   # wiki
            {"obj": "obj.mahogany_logs", "weight": 3, "count": 2, "rolls": 9},   # wiki
            {"shared": "herb", "weight": 13},   # wiki
            {"shared": "rareSeed", "weight": 18},   # wiki
            {"shared": "seed", "weight": 15},   # wiki
            {"shared": "gem", "weight": 5},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.cert_raw_lobster", "num": 5, "den": 136, "count": "60..80", "noted": True},   # wiki
            {"obj": "obj.cert_snape_grass", "num": 10, "den": 136, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.irit_seed", "num": 10, "den": 136, "count": "10..15"},   # wiki
            {"obj": "obj.cert_unicorn_horn", "num": 5, "den": 136, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.cert_limpwurt_root", "num": 10, "den": 136, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.cert_yew_logs", "num": 15, "den": 136, "count": "70..90", "noted": True},   # wiki
            {"obj": "obj.cert_raw_monkfish", "num": 15, "den": 136, "count": "60..80", "noted": True},   # wiki
            {"obj": "obj.cert_white_berries", "num": 20, "den": 136, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.kwuarm_seed", "num": 30, "den": 136, "count": "8..15"},   # wiki
            {"obj": "obj.ranarr_seed", "num": 16, "den": 136, "count": "8..15"},   # wiki
            {"obj": "obj.harmless_black_mask_10", "num": 1, "den": 512, "rolls": 9},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
