# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Nylocas Prinkipas — spell caster."""
template = "spell_caster"
npc_ids = [10805]
spell = "fire_wave"          # inferred: wiki max_hit=38        VERIFY
max_hit = 38                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 15)   # wiki
stats = {"attack": 200, "strength": 175, "defence": 25, "hitpoints": 400, "magic": 25, "ranged": 175}   # wiki
bonuses = {"attbns": 0, "strbns": 30, "amagic": 300, "mbns": 300, "arange": 0, "rngbns": 30, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "One of Verzik's slightly larger pets."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7989    # top_spider_magic_attack
block_anim = 7988     # top_spider_magic_idle (idle fallback)
death_anim = 7991     # top_spider_magic_death
death_anim_ticks = 5
attack_sounds = ['synth_4006']
death_sounds = ['synth_4010', 'synth_3289', 'synth_3984']
extra_anims = {'top_spider_magic_meleeattack': 7990, 'top_spider_magic_death_detonate': 7992, 'top_spider_magic_attack_quiet': 14392, 'top_spider_magic_meleeattack_quiet': 14393, 'top_spider_magic_death_quiet': 14394}   # db — review for spec use
