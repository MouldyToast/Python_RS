# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Big Snake."""
template = "melee"
npc_ids = [2978]
max_hit = 14                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 60, "strength": 60, "defence": 60, "hitpoints": 120, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 66, "strbns": 62, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
poisonous = {"damage": 1}   # wiki — poisons the player on hit
xp_bonus = 2.5   # wiki
examine = 'A big snake.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3538    # royal_sea_snake_attack
block_anim = 3539     # royal_sea_snake_defend
death_anim = 3540     # royal_sea_snake_death
death_anim_ticks = 4
extra_anims = {'royal_sea_snake_mother_defend': 4038, 'royal_sea_snake_mother_death': 4039, 'royal_sea_snake_mother_attack': 4040, 'royal_sea_snake_mother_ranged_attack': 4041}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.hundred_ilm_snake_corpse"},   # wiki
    ],
}
