# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Hellhound."""
template = "melee"
npc_ids = [3133]
max_hit = 13                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 25                   # wiki
aggressive = False             # wiki
attributes = ['demon']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 107, "strength": 116, "defence": 106, "hitpoints": 116, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 116.0, "category": 'Hellhounds', "masters": ['krystilia', 'vannaka', 'chaeldar', 'nieve', 'duradel']}   # wiki
examine = 'From the maws of hell.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6559    # dog_update_wolf_attack
block_anim = 6557     # dog_update_wolf_defend
death_anim = 6558     # dog_update_wolf_death
death_anim_ticks = 5
extra_anims = {'dog_update_wolf_death_quick': 8335}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.vile_ashes"},   # cache param_46 (= wiki)
    ],
    "tertiary": [
        {"obj": "obj.arceuus_corpse_hellhound", "num": 1, "den": 40},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 64, "clue": "hard"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
