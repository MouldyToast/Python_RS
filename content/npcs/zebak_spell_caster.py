# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Zebak — spell caster."""
template = "boss"
spec = None  # hand-written spec in content/bosses/
npc_ids = [11730, 11732]
spell = "fire_wave"          # inferred: cb=371        VERIFY
attack_rate = 7                # cache param_14
attack_style = 'melee, ranged, magic'        # wiki
# max_hit above is first of wiki "38 (Melee), 16 (Magic), 16 (Ranged)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = ['amascutnpc']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 250, "strength": 140, "defence": 70, "hitpoints": 580, "magic": 100, "ranged": 120}   # wiki
bonuses = {"attbns": 160, "strbns": 100, "amagic": 215, "mbns": 30, "arange": 220, "rngbns": 16, "dstab": 160, "dslash": 160, "dcrush": 260, "dmagic": 200, "dlight": 110, "dstandard": 110, "dheavy": 110}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 62.5   # wiki
examine = 'A big gluttonous croc.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9628    # npc_zebak01_attack_roar
block_anim = 9618     # npc_zebak01_idle (idle fallback)
death_anim = 9634     # npc_zebak01_death
attack_sounds = ['synth_5860', 'synth_5836', 'synth_5838', 'synth_5851', 'synth_5863']
death_sounds = ['synth_5841', 'synth_5824', 'synth_5898']
extra_anims = {'npc_zebak01_attack_melee': 9620, 'npc_zebak01_attack_melee_enraged': 9622, 'npc_zebak01_attack_ranged': 9624, 'npc_zebak01_attack_ranged_enraged': 9626, 'npc_zebak01_attack_tail': 9630, 'npc_zebak01_attack_special': 9632}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.toa_book_zebak"},   # wiki
        # {"obj": None},  # VERIFY unresolved: wiki name 'Fang (Tombs of Amascut)'
    ],
}
