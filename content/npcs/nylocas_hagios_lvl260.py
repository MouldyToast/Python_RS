# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Nylocas Hagios — spell caster."""
template = "spell_caster"
npc_ids = [8347, 8353, 10796, 10802]
spell = "fire_wave"          # inferred: wiki max_hit=24        VERIFY
max_hit = 24                    # wiki
attack_rate = 3                # cache param_14
attack_style = 'magic'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 15)   # wiki
stats = {"attack": 250, "strength": 230, "defence": 20, "hitpoints": 22, "magic": 20, "ranged": 250}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 500, "mbns": 500, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "One of Verzik's pets."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7989    # top_spider_magic_attack
block_anim = 7988     # top_spider_magic_idle (idle fallback)
death_anim = 7991     # top_spider_magic_death
death_anim_ticks = 5
attack_sounds = ['synth_4006']
death_sounds = ['synth_4010', 'synth_3289', 'synth_3984']
extra_anims = {'top_spider_magic_meleeattack': 7990, 'top_spider_magic_death_detonate': 7992, 'top_spider_magic_attack_quiet': 14392, 'top_spider_magic_meleeattack_quiet': 14393, 'top_spider_magic_death_quiet': 14394}   # db — review for spec use
