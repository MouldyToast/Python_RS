# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Kephri — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [11719]
spell = "fire_wave"          # inferred: wiki max_hit=24        VERIFY
max_hit = 24                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = ['amascutnpc']                # wiki
elemental_weakness = ("fire", 40)   # wiki
stats = {"attack": 0, "strength": 0, "defence": 80, "hitpoints": 150, "magic": 125, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 125, "mbns": 50, "arange": 0, "rngbns": 0, "dstab": 60, "dslash": 300, "dcrush": 100, "dmagic": 200, "dlight": 300, "dstandard": 300, "dheavy": 300}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'The cursed mother.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9575    # npc_kephri_attack_ranged
block_anim = 9572     # npc_kephri_idle (idle fallback)
death_anim = 9582     # npc_kephri_death
attack_sounds = ['synth_6418', 'synth_6430', 'synth_6487', 'synth_6457', 'synth_6422', 'synth_6451', 'synth_6455']
death_sounds = ['synth_6471']
extra_anims = {'npc_kephri_attack_ranged_radial': 9576, 'npc_kephri_attack_magic_radial': 9577, 'npc_kephri_attack_special_eggs': 9578}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.toa_book_kephri"},   # wiki
        {"obj": "obj.toa_kephri_poo"},   # wiki
    ],
}
