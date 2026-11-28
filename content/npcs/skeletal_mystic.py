# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Skeletal Mystic — spell caster."""
template = "spell_caster"
npc_ids = [7604, 7605, 7606]
spell = "wind_strike"          # inferred: cb=0        VERIFY
attack_rate = 4                # wiki attack_speed
attack_style = 'magic, melee'        # wiki
aggressive = False             # wiki
attributes = ['undead']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 210, "strength": 210, "defence": 280, "hitpoints": 240, "magic": 210, "ranged": 1}   # wiki
bonuses = {"attbns": 85, "strbns": 50, "amagic": 40, "mbns": 38, "arange": 0, "rngbns": 0, "dstab": 155, "dslash": 155, "dcrush": 75, "dmagic": 140, "dlight": 115, "dstandard": 115, "dheavy": 75}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 240.0, "category": 'Skeletons', "masters": ['turael', 'spria', 'mazchna']}   # wiki
xp_bonus = 30.0   # wiki
examine = 'Sounds like some kind of hybrid clothing, actually.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5487    # skeleton_update_attack_sword
block_anim = 5489     # skeleton_update_defend
death_anim = 5491     # skeleton_update_death
death_anim_ticks = 6
extra_anims = {'skeleton_update_attack_weapon': 5485, 'skeleton_update_attack_weapon_transparent': 5486, 'skeleton_update_attack_sword_transparent': 5488, 'skeleton_update_defend_transparent': 5490, 'skeleton_update_death_transparent': 5492, 'skeleton_update_giant_attack': 5499, 'skeleton_update_giant_attack_transparent': 5500, 'skeleton_update_giant_defend': 5501, 'skeleton_update_giant_defend_transparent': 5502, 'skeleton_update_giant_death': 5503, 'skeleton_update_giant_death_transparent': 5504, 'skeleton_update_giant_vary3_attack': 5507, 'skeleton_update_giant_vary3_defend': 5508, 'skeleton_update_giant_vary3_death': 5509, 'skeleton_update_champion_attack': 5512, 'skeleton_update_champion_defend': 5513, 'skeleton_update_champion_death': 5514, 'skeleton_update_champ_spotanim': 5515, 'skeleton_update_gorilla_attack': 5519, 'skeleton_update_gorilla_defend': 5520, 'skeleton_update_gorilla_death': 5521, 'skeleton_update_thrall_spawn': 9048, 'skeleton_update_champion_attack_thrall': 13672, 'skeleton_update_champion_defend_thrall': 13673, 'skeleton_update_champion_death_thrall': 13674, 'skeleton_update_thrall_spawn_raised': 13684}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
        {"obj": "obj.raids_seed_golpar", "count": "5..10"},   # wiki  VERIFY: cache param_46=big_bones
        {"obj": "obj.raids_seed_buchuleaf", "count": "5..10"},   # wiki  VERIFY: cache param_46=big_bones
        {"obj": "obj.raids_seed_noxifer", "count": "5..10"},   # wiki  VERIFY: cache param_46=big_bones
    ],
    "tertiary": [
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
