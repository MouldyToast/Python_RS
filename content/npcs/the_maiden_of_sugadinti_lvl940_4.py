# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""The Maiden of Sugadinti — spell caster."""
template = "spell_caster"
npc_ids = [8360, 10822]
spell = "fire_wave"          # inferred: wiki max_hit=36        VERIFY
max_hit = 36                    # wiki
attack_rate = 10                # wiki attack_speed
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 350, "strength": 350, "defence": 200, "hitpoints": 3500, "magic": 350, "ranged": 350}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 300, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'This is the fate of those who cross the vampyres.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8091    # maiden_attack_blood
block_anim = 8090     # maiden_idle (idle fallback)
death_anim = 8093     # maiden_death_a
death_anim_ticks = 3
attack_sounds = ['synth_4002']
death_sounds = ['synth_3955', 'synth_3942', 'synth_3958']
extra_anims = {'maiden_attack_special': 8092, 'maiden_death_b': 8094, 'maiden_spawn': 14399}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.tob_book_maiden"},   # wiki
    ],
}
