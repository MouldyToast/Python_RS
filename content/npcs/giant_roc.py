# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Giant Roc."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [763, 6384]
attack_rate = 6                # cache param_14
attack_style = 'crush, ranged'        # wiki
# max_hit above is first of wiki "14 (Melee), 20 (Ranged)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 35)   # wiki
stats = {"attack": 130, "strength": 130, "defence": 100, "hitpoints": 250, "magic": 1, "ranged": 130}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 150, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 250.0, "category": 'Birds', "masters": ['turael', 'spria']}   # wiki
xp_bonus = -90.0   # wiki
examine = 'A very, very large mountain-dwelling bird.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5023    # myarm_roc_flap_attack
block_anim = 5026     # myarm_roc_defend
death_anim = 5027     # myarm_roc_death
death_anim_ticks = 3
extra_anims = {'myarm_roc_peck_attack': 5024, 'myarm_roc_rock_attack': 5025, 'myarm_roc_baby_attack': 5031, 'myarm_roc_baby_death': 5033}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "tertiary": [
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
