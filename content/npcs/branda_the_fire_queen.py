# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Branda the Fire Queen."""
# classification: wiki attack_style override ('crush')
template = "melee"
npc_ids = [12596]
attack_rate = 7                # cache param_14
attack_style = 'crush'        # wiki
# max_hit above is first of wiki "26 (Melee), 12 (Wall)" (multi-style)   VERIFY
respawn = 30                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 50)   # wiki
stats = {"attack": 300, "strength": 250, "defence": 100, "hitpoints": 600, "magic": 100, "ranged": 150}   # wiki
bonuses = {"attbns": 150, "strbns": 0, "amagic": 100, "mbns": 100, "arange": 100, "rngbns": 100, "dstab": 12, "dslash": 12, "dcrush": 0, "dmagic": 700, "dlight": 700, "dstandard": 700, "dheavy": 700}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 735.0, "category": 'Fire Giants', "masters": ['vannaka', 'chaeldar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 22.5   # wiki
examine = 'Wields the primal force of fire. Majestic and fearsome.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 11981   # fire_giant_branda_queen_attack_aoe01
block_anim = 11970    # fire_giant_branda_queen_idle01 (idle fallback)
death_anim = 11992    # fire_giant_branda_queen_death01
death_anim_ticks = 5
attack_sounds = ['synth_10153', 'synth_10154']
death_sounds = ['synth_10162']
extra_anims = {'fire_giant_branda_queen_spawn01': 11966, 'fire_giant_branda_queen_attack_melee01': 11974, 'fire_giant_branda_queen_attack_summon01': 11976, 'fire_giant_branda_queen_attack_summon02': 11978, 'fire_giant_branda_queen_attack_aoe02': 11982}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.desiccated_page", "count": "10..19"},   # wiki
    ],
}
