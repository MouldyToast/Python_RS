# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Nylocas Hagios — spell caster."""
template = "spell_caster"
npc_ids = [10843, 15978]
spell = "earth_strike"          # inferred: wiki max_hit=5        VERIFY
max_hit = 5                    # wiki
attack_rate = 3                # cache param_14
attack_style = 'magic'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 15)   # wiki
stats = {}                     # no wiki data
bonuses = {"dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7989    # top_spider_magic_attack
block_anim = 7988     # top_spider_magic_idle (idle fallback)
death_anim = 7991     # top_spider_magic_death
death_anim_ticks = 5
attack_sounds = ['synth_4006']
death_sounds = ['synth_4010', 'synth_3289', 'synth_3984']
extra_anims = {'top_spider_magic_meleeattack': 7990, 'top_spider_magic_death_detonate': 7992, 'top_spider_magic_attack_quiet': 14392, 'top_spider_magic_meleeattack_quiet': 14393, 'top_spider_magic_death_quiet': 14394}   # db — review for spec use
