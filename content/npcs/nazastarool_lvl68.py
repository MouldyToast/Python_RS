# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Nazastarool."""
template = "melee"
npc_ids = [5354]
max_hit = 8                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("earth", 40)   # wiki
stats = {"attack": 58, "strength": 54, "defence": 58, "hitpoints": 70, "magic": 0, "ranged": 0}   # wiki
bonuses = {"attbns": 15, "strbns": 15, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 5, "dslash": 5, "dcrush": 5, "dmagic": 5, "dlight": 5, "dstandard": 5, "dheavy": 5}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 70.0, "category": 'Skeletons', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = 'A giant skeleton of huge strength and devastating power.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5507    # skeleton_update_giant_vary3_attack
block_anim = 5508     # skeleton_update_giant_vary3_defend
death_anim = 5509     # skeleton_update_giant_vary3_death
death_anim_ticks = 9

drops = {
    "always": [
        {"obj": "obj.zqcorpse"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.rag_zombie_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.champions_challenge_skeleton", "num": 1, "den": 5000},   # wiki
        {"obj": "obj.champions_challenge_zombie", "num": 1, "den": 5000},   # wiki
    ],
}
