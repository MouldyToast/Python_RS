# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Verzik Vitur — spell caster."""
template = "spell_caster"
npc_ids = [10835]
spell = "fire_wave"          # inferred: cb=512        VERIFY
attack_rate = 7                # cache param_14
attack_style = 'typeless crush, magic, ranged'        # wiki
# max_hit above is first of wiki "36 (melee), 20 (magic), 20 (ranged)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 180, "strength": 200, "defence": 120, "hitpoints": 2400, "magic": 180, "ranged": 180}   # wiki
bonuses = {"attbns": 32, "strbns": 46, "amagic": 20, "mbns": 5, "arange": 20, "rngbns": 5, "dstab": 30, "dslash": 10, "dcrush": 30, "dmagic": 60, "dlight": 100, "dstandard": 100, "dheavy": 100}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 30.0   # wiki
examine = "There's something very disconcerting about her."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8123    # verzik_phase3_attack_melee
block_anim = 8120     # verzik_phase3_idle (idle fallback)
death_anim = 8128     # verzik_phase3_death_a
death_anim_ticks = 2
attack_sounds = ['synth_3957', 'synth_3936']
extra_anims = {'verzik_phase3_spawn': 8119, 'verzik_phase3_attack_magic': 8124, 'verzik_phase3_attack_ranged': 8125, 'verzik_phase3_attack_powerblast': 8126, 'verzik_phase3_attack_webspin': 8127, 'verzik_phase3_death_b': 8129, 'verzik_phase3_attack_summon': 14406}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.tob_book_verzik"},   # wiki
    ],
}
