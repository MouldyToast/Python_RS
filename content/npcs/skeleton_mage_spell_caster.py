# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Skeleton Mage — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [4319]
spell = "earth_bolt"          # inferred: wiki max_hit=11        VERIFY
max_hit = 11                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magic'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("earth", 35)   # wiki
stats = {"attack": 10, "strength": 10, "defence": 60, "hitpoints": 80, "magic": 100, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 15, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 80.0, "category": 'Skeletons', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = "Doesn't seem to want to go away."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5487    # skeleton_update_attack_sword
block_anim = 5489     # skeleton_update_defend
death_anim = 5491     # skeleton_update_death
death_anim_ticks = 6
extra_anims = {'skeleton_update_attack_weapon': 5485, 'skeleton_update_attack_weapon_transparent': 5486, 'skeleton_update_attack_sword_transparent': 5488, 'skeleton_update_defend_transparent': 5490, 'skeleton_update_death_transparent': 5492, 'skeleton_update_giant_attack': 5499, 'skeleton_update_giant_attack_transparent': 5500, 'skeleton_update_giant_defend': 5501, 'skeleton_update_giant_defend_transparent': 5502, 'skeleton_update_giant_death': 5503, 'skeleton_update_giant_death_transparent': 5504, 'skeleton_update_giant_vary3_attack': 5507, 'skeleton_update_giant_vary3_defend': 5508, 'skeleton_update_giant_vary3_death': 5509, 'skeleton_update_champion_attack': 5512, 'skeleton_update_champion_defend': 5513, 'skeleton_update_champion_death': 5514, 'skeleton_update_champ_spotanim': 5515, 'skeleton_update_gorilla_attack': 5519, 'skeleton_update_gorilla_defend': 5520, 'skeleton_update_gorilla_death': 5521, 'skeleton_update_thrall_spawn': 9048, 'skeleton_update_champion_attack_thrall': 13672, 'skeleton_update_champion_defend_thrall': 13673, 'skeleton_update_champion_death_thrall': 13674, 'skeleton_update_thrall_spawn_raised': 13684}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.ashes"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.pink_skirt", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.mindrune", "weight": 12, "count": "7..9"},   # wiki
            {"obj": "obj.chaosrune", "weight": 10, "count": "3..4"},   # wiki
            {"obj": "obj.lawrune", "weight": 12, "count": "2..3"},   # wiki
            {"obj": "obj.naturerune", "weight": 11, "count": "1..3"},   # wiki
            {"obj": "obj.uncut_opal", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.cert_pot_flour", "weight": 10, "count": 1, "noted": True},   # wiki
            {"obj": "obj.iron_bar", "weight": 5, "count": "1..2"},   # wiki
            {"obj": "obj.coins", "weight": 33, "count": "25..54"},   # wiki
            {"obj": "obj.big_bones", "weight": 6, "count": "2..4"},   # wiki
            {"shared": "herb", "weight": 12},   # wiki
            {"shared": "gem", "weight": 5},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.champions_challenge_skeleton", "num": 1, "den": 5000},   # wiki
    ],
}
