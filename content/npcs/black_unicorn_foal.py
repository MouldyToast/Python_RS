# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Black unicorn Foal."""
template = "melee"
npc_ids = [3911]
max_hit = 3                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 20                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 18, "strength": 18, "defence": 18, "hitpoints": 25, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Cute but evil.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6376    # unicorn_rework_attack
block_anim = 6375     # unicorn_rework_defend
death_anim = 6377     # unicorn_rework_death
death_anim_ticks = 3
extra_anims = {'unicorn_rework_pitfall_death': 10928, 'unicorn_rework_leap_proj1': 10930, 'unicorn_rework_leap_proj2': 10931}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
}
