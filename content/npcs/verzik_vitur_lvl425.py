# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Verzik Vitur — spell caster."""
template = "spell_caster"
npc_ids = [10831]
spell = "fire_wave"          # inferred: wiki max_hit=60        VERIFY
max_hit = 60                    # wiki
attack_rate = 14                # wiki attack_speed
attack_style = 'magic'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 180, "strength": 150, "defence": 10, "hitpoints": 1200, "magic": 180, "ranged": 180}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 32, "mbns": 140, "arange": 32, "rngbns": 50, "dstab": 10, "dslash": 10, "dcrush": 10, "dmagic": 10, "dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "There's something very disconcerting about her."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8109    # verzik_phase1_attack_magic
block_anim = 8110     # verzik_phase1_defend
death_anim = 8111     # verzik_phase1_death
death_anim_ticks = 4
attack_sounds = ['synth_3543', 'synth_3986']
death_sounds = ['synth_3960', 'synth_3934']

drops = {
    "always": [
        {"obj": "obj.tob_book_verzik"},   # wiki
    ],
}
