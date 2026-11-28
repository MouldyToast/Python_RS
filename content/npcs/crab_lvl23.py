# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Crab."""
template = "melee"
npc_ids = [4819]
max_hit = 3                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 10                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 20)   # wiki
stats = {"attack": 19, "strength": 20, "defence": 26, "hitpoints": 19, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 19.0, "category": 'Crabs', "masters": ['mazchna', 'vannaka', 'chaeldar']}   # wiki
examine = 'Nice claw!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3428    # crab_attack
block_anim = 3429     # crab_block
death_anim = 3430     # crab_death
death_anim_ticks = 1
extra_anims = {'crab_boss_spawn': 12481, 'crab_boss_death': 12482, 'crab_boss_attack': 12483, 'crab_boss_remains_idle_spot': 12486}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.hundred_pirate_giant_crab_meat"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 8,
        "entries": [
            {"obj": "obj.hundred_pirate_crab_shell_claw", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.hundred_pirate_crab_shell_head", "weight": 1, "count": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.oystershell", "num": 1, "den": 10, "count": 2},   # wiki
        ],
    },
}
