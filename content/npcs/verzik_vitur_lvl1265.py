# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Verzik Vitur — spell caster."""
template = "spell_caster"
npc_ids = [10850]
spell = "fire_wave"          # inferred: wiki max_hit=44        VERIFY
max_hit = 44                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush, magic, ranged'        # wiki
# max_hit above is first of wiki "44, 50 (bounce), ~80 (bounce after standing underneath)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 400, "strength": 400, "defence": 200, "hitpoints": 3500, "magic": 400, "ranged": 400}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 80, "mbns": 80, "arange": 80, "rngbns": 80, "dstab": 100, "dslash": 60, "dcrush": 100, "dmagic": 70, "dlight": 250, "dstandard": 250, "dheavy": 250}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 30.0   # wiki
examine = "There's something very disconcerting about her."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8114    # verzik_phase2_attack_magic
block_anim = 8113     # verzik_phase2_idle (idle fallback)
death_anim = 8118     # verzik_phase2_death
death_anim_ticks = 2
attack_sounds = ['synth_3987']
death_sounds = ['synth_3542']
extra_anims = {'verzik_phase2_spawn': 8112, 'verzik_phase2_lightning_spot': 8115, 'verzik_phase2_attack_melee': 8116}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.tob_book_verzik"},   # wiki
    ],
}
