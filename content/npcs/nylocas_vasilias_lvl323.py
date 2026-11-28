# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Nylocas Vasilias."""
template = "ranged"
npc_ids = [15985]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 24                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'stab, magic, ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 15)   # wiki
stats = {}                     # no wiki data
bonuses = {"dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = 7.5   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7999    # top_spider_ranged_attack
block_anim = 7993     # top_spider_ranged_idle (idle fallback)
death_anim = 7998     # top_spider_ranged_death
death_anim_ticks = 5
attack_sounds = ['synth_3953', 'synth_3966']
death_sounds = ['synth_3978', 'synth_3232', 'synth_3943']
extra_anims = {'top_spider_ranged_death_detonate': 8000, 'top_spider_ranged_meleeattack': 8001, 'top_spider_ranged_death_quiet': 14389, 'top_spider_ranged_attack_quiet': 14390, 'top_spider_ranged_meleeattack_quiet': 14391}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.tob_book_nylocas"},   # wiki
    ],
}
