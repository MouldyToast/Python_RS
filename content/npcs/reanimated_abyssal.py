# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Reanimated abyssal."""
template = "melee"
npc_ids = [7038]
max_hit = 8                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = ['demon']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 97, "strength": 67, "defence": 135, "hitpoints": 35, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 20, "dcrush": 20, "dmagic": 0, "dlight": 20, "dstandard": 20, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 35.0, "category": 'Abyssal Demons', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel', 'krystilia']}   # wiki
examine = 'This creature has been dragged back from the grave.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1537    # abyssal_attack
block_anim = 2182     # abyssal_leech_defend
death_anim = 1538     # abyssal_death
death_anim_ticks = 2
extra_anims = {'abyssal_leech_attack': 2181, 'abyssal_leech_death': 2183, 'abyssal_pyramid_ranged_attack': 2186, 'abyssal_pyramid_attack': 2187, 'abyssal_pyramid_defend': 2188, 'abyssal_pyramid_death': 2189, 'abyssal_walker_attack': 2192, 'abyssal_walker_defend': 2193, 'abyssal_walker_death': 2194, 'abyssal_dagger_block': 3295, 'abyssal_bludgeon_crush': 3298, 'abyssal_bludgeon_special_attack': 3299, 'abyssal_dagger_special': 3300, 'abyssal_dagger_special_spotanim': 4520, 'abyssal_spawn_death': 4521, 'abyssal_spawn_attack': 4522, 'abyssal_spawn_defend': 4523, 'abyssal_spawn_idle': 4524, 'abyssal_spawn_walk': 4525, 'abyssal_spawn_projanim': 4526, 'abyssal_tentacle_attack': 7109, 'abyssal_miasma_spotanim': 7115, 'abyssal_scion_spawn': 7123, 'abyssal_scion_attack_melee': 7126, 'abyssal_scion_attack_ranged': 7127, 'abyssal_scion_defend': 7128, 'abyssal_scion_death': 7129}   # db — review for spec use

drops = {
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
