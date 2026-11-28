# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Verzik Vitur — spell caster."""
template = "spell_caster"
npc_ids = [8370, 10848]
spell = "fire_wave"          # inferred: wiki max_hit=137        VERIFY
max_hit = 137                    # wiki
attack_rate = 14                # wiki attack_speed
attack_style = 'magic'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 400, "strength": 400, "defence": 20, "hitpoints": 2000, "magic": 400, "ranged": 400}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 80, "mbns": 150, "arange": 80, "rngbns": 80, "dstab": 20, "dslash": 20, "dcrush": 20, "dmagic": 20, "dlight": 20, "dstandard": 20, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 5.0   # wiki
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
