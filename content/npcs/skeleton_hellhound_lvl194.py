# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Skeleton Hellhound."""
template = "melee"
npc_ids = [6613]
max_hit = 26                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("earth", 30)   # wiki
stats = {"attack": 210, "strength": 250, "defence": 150, "hitpoints": 30, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 101, "dslash": 103, "dcrush": 10, "dmagic": 180, "dlight": 266, "dstandard": 266, "dheavy": 266}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 33.0, "category": 'Hellhounds, Skeletons', "masters": ['turael', 'spria', 'krystilia', 'mazchna', 'vannaka', 'chaeldar', 'nieve', 'duradel']}   # wiki
xp_bonus = 5.0   # wiki
examine = 'Can never possibly go hungry.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6559    # dog_update_wolf_attack
block_anim = 6557     # dog_update_wolf_defend
death_anim = 6558     # dog_update_wolf_death
death_anim_ticks = 5
extra_anims = {'dog_update_wolf_death_quick': 8335}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.big_bones"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.champions_challenge_skeleton", "num": 1, "den": 5000},   # wiki
    ],
}
