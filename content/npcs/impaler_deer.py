# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Impaler deer."""
template = "melee"
npc_ids = [15759]
max_hit = 12                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 200, "strength": 110, "defence": 30, "hitpoints": 50, "magic": 10, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A not so noble creature!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6376    # unicorn_rework_attack
block_anim = 6375     # unicorn_rework_defend
death_anim = 6377     # unicorn_rework_death
death_anim_ticks = 3
extra_anims = {'unicorn_rework_pitfall_death': 10928, 'unicorn_rework_leap_proj1': 10930, 'unicorn_rework_leap_proj2': 10931}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.raw_impaler_meat"},   # wiki
        {"obj": "obj.bones"},   # wiki
    ],
}
