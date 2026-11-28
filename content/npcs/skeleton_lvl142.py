# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Skeleton."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [5237]
max_hit = 10                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
respawn = 100                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("earth", 35)   # wiki
stats = {"attack": 180, "strength": 90, "defence": 110, "hitpoints": 77, "magic": 110, "ranged": 1}   # wiki
bonuses = {"attbns": 50, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 110.0, "category": 'Skeletons', "masters": ['turael', 'spria', 'mazchna']}   # wiki
xp_bonus = 2.5   # wiki
examine = 'It looks just a bit... underfed.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5519    # skeleton_update_gorilla_attack
block_anim = 5520     # skeleton_update_gorilla_defend
death_anim = 5521     # skeleton_update_gorilla_death
death_anim_ticks = 5

drops = {
    "always": [
        # {"obj": None},  # VERIFY unresolved: wiki name 'Bones (Ape Atoll)'
        # cache param_46=mm_skeleton_bones not in wiki 100% rows — wiki emitted, VERIFY
    ],
    "tertiary": [
        {"obj": "obj.champions_challenge_skeleton", "num": 1, "den": 5000},   # wiki
    ],
}
