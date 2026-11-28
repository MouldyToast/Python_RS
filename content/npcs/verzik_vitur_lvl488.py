# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Verzik Vitur — spell caster."""
template = "spell_caster"
npc_ids = [10833]
spell = "fire_blast"          # inferred: wiki max_hit=16        VERIFY
max_hit = 16                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush, magic, ranged'        # wiki
# max_hit above is first of wiki "16, 16 (bounce), ~34 (bounce after standing underneath)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 200, "strength": 150, "defence": 120, "hitpoints": 1600, "magic": 180, "ranged": 180}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 32, "mbns": 50, "arange": 32, "rngbns": 50, "dstab": 40, "dslash": 20, "dcrush": 40, "dmagic": 40, "dlight": 180, "dstandard": 180, "dheavy": 180}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 7.5   # wiki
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
