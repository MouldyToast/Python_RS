# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Redeyes — spell caster."""
template = "spell_caster"
npc_ids = [11272]
spell = "water_blast"          # inferred: wiki max_hit=14        VERIFY
max_hit = 14                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'melee, magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 70, "strength": 70, "defence": 70, "hitpoints": 160, "magic": 70, "ranged": 1}   # wiki
bonuses = {"attbns": 36, "strbns": 46, "amagic": 36, "mbns": 46, "arange": 0, "rngbns": 0, "dstab": 10, "dslash": 10, "dcrush": 5, "dmagic": 5, "dlight": 20, "dstandard": 20, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 160.0, "category": 'Goblins, Skeletons', "masters": ['turael', 'spria', 'mazchna']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": True, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A goblin high priest, back from the grave.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6188    # slice_surface_goblin_squat_attack_spear
block_anim = 6183     # slice_surface_goblin_defend
death_anim = 6182     # slice_surface_goblin_death
death_anim_ticks = 3
extra_anims = {'slice_surface_goblin_squat_unarmed_attack': 6184, 'slice_surface_goblin_squat_ready_spear': 6186, 'slice_surface_goblin_squat_walk_spear': 6187, 'slice_surface_goblin_squat_spear_attack_shield': 6199, 'slice_surface_goblin_squat_shield_spear_ready': 6200}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.lotg_bone_highpriest4"},   # cache param_46 (= wiki)
    ],
}
