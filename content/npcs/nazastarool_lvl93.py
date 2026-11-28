# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Nazastarool."""
template = "melee"
npc_ids = [5355]
max_hit = 9                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("wind", 20)   # wiki
stats = {"attack": 85, "strength": 80, "defence": 80, "hitpoints": 80, "magic": 0, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 80.0, "category": 'Ghosts', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = 'A giant ghost of huge strength and devastating power.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5532    # ghost_update_normal_attack
block_anim = 5533     # ghost_update_normal_defend
death_anim = 5534     # ghost_update_normal_death
death_anim_ticks = 6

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
