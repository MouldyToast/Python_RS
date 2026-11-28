# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Glod (hard)."""
template = "melee"
npc_ids = [6297]
max_hit = 25                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 50)   # wiki
stats = {"attack": 230, "strength": 240, "defence": 110, "hitpoints": 255, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 105, "dslash": 110, "dcrush": 130, "dmagic": 125, "dlight": 100, "dstandard": 80, "dheavy": 100}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 10.0   # wiki
examine = 'A cloud giant.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6501    # grim_giant_attack
block_anim = 6503     # grim_giant_defend
death_anim = 6502     # grim_giant_death
death_anim_ticks = 9
extra_anims = {'grim_giant_mouse_attack': 6519, 'grim_giant_mouse_defend': 6520, 'grim_giant_mouse_death': 6521}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "tertiary": [
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
