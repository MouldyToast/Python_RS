# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Strongbones — spell caster."""
template = "spell_caster"
npc_ids = [11273]
spell = "wind_wave"          # inferred: wiki max_hit=18        VERIFY
max_hit = 18                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magic, melee, ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 90, "strength": 90, "defence": 90, "hitpoints": 200, "magic": 90, "ranged": 90}   # wiki
bonuses = {"attbns": 38, "strbns": 50, "amagic": 38, "mbns": 50, "arange": 38, "rngbns": 50, "dstab": 10, "dslash": 10, "dcrush": 5, "dmagic": 5, "dlight": 20, "dstandard": 20, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 200.0, "category": 'Goblins, Skeletons', "masters": ['turael', 'spria', 'mazchna']}   # wiki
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
        {"obj": "obj.lotg_bone_highpriest5"},   # cache param_46 (= wiki)
    ],
}
