# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Verzik Vitur — spell caster."""
template = "spell_caster"
npc_ids = [8374, 10852]
spell = "fire_wave"          # inferred: cb=1520        VERIFY
attack_rate = 7                # cache param_14
attack_style = 'typeless crush, magic, ranged'        # wiki
# max_hit above is first of wiki "63 (melee), 33 (magic), 33 (ranged)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 400, "strength": 400, "defence": 150, "hitpoints": 3500, "magic": 300, "ranged": 300}   # wiki
bonuses = {"attbns": 80, "strbns": 30, "amagic": 80, "mbns": 5, "arange": 80, "rngbns": 5, "dstab": 70, "dslash": 30, "dcrush": 70, "dmagic": 100, "dlight": 230, "dstandard": 230, "dheavy": 230}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 57.5   # wiki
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
