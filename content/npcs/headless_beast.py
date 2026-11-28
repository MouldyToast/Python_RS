# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Headless Beast."""
template = "melee"
npc_ids = [10493, 10506]
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
# max_hit above is first of wiki "10 (Melee), 16 (Special attack)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 60, "strength": 86, "defence": 42, "hitpoints": 100, "magic": 42, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 18, "dslash": 18, "dcrush": 18, "dmagic": 6, "dlight": 52, "dstandard": 52, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": True, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Looks like it might have been a bear once.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4925    # bear_rework_attack
block_anim = 4927     # bear_rework_defend
death_anim = 4929     # bear_rework_death
death_anim_ticks = 3
extra_anims = {'bear_rework_cub_attack': 4926, 'bear_rework_cub_defend': 4928, 'bear_rework_cub_death': 4930}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
