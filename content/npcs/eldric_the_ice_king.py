# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Eldric the Ice King."""
# classification: wiki attack_style override ('crush')
template = "melee"
npc_ids = [14147]
attack_rate = 7                # cache param_14
attack_style = 'crush'        # wiki
# max_hit above is first of wiki "26 (Melee), 12 (Wall)" (multi-style)   VERIFY
respawn = 30                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 300, "strength": 250, "defence": 100, "hitpoints": 600, "magic": 100, "ranged": 150}   # wiki
bonuses = {"attbns": 150, "strbns": 0, "amagic": 100, "mbns": 100, "arange": 100, "rngbns": 100, "dstab": 12, "dslash": 12, "dcrush": 0, "dmagic": 700, "dlight": 700, "dstandard": 700, "dheavy": 700}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 735.0, "category": 'Ice Giants', "masters": ['vannaka']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 22.5   # wiki
examine = 'Wields the primal force of ice. Kingly and formidable.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 11973   # ice_giant_eldric_king_attack_melee01
block_anim = 11969    # ice_giant_eldric_king_idle01 (idle fallback)
death_anim = 11987    # ice_giant_eldric_king_death01
death_anim_ticks = 5
attack_sounds = ['synth_10132', 'synth_10127', 'synth_10114']
death_sounds = ['synth_10109', 'synth_10125']
extra_anims = {'ice_giant_eldric_king_spawn01': 11963, 'ice_giant_eldric_king_attack_summon01': 11975, 'ice_giant_eldric_king_attack_summon02': 11977}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.desiccated_page", "count": "10..19"},   # wiki
    ],
}
