# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Nylocas Vasilias — spell caster."""
template = "spell_caster"
npc_ids = [10808, 10809]
spell = "fire_wave"          # inferred: wiki max_hit=105        VERIFY
max_hit = 105                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'stab, magic, ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 15)   # wiki
stats = {"attack": 400, "strength": 350, "defence": 50, "hitpoints": 2500, "magic": 50, "ranged": 350}   # wiki
bonuses = {"attbns": 0, "strbns": 60, "amagic": 600, "mbns": 600, "arange": 0, "rngbns": 60, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 20.0   # wiki
examine = "One of Verzik's rather large pets."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8004    # top_spider_melee_attack
block_anim = 8002     # top_spider_melee_idle (idle fallback)
death_anim = 8005     # top_spider_melee_death
death_anim_ticks = 5
attack_sounds = ['synth_3932']
death_sounds = ['synth_3980', 'synth_4011', 'synth_3992']
extra_anims = {'top_spider_melee_death_detonate': 8006, 'top_spider_melee_spawn': 8075, 'top_spider_melee_spawn_noloop': 9030, 'top_spider_melee_attack_quiet': 14387, 'top_spider_melee_death_quiet': 14388}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.tob_book_nylocas"},   # wiki
    ],
}
