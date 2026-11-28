# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Swamp snake."""
template = "melee"
npc_ids = [5616]
max_hit = 12                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 70, "strength": 110, "defence": 80, "hitpoints": 125, "magic": 30, "ranged": 30}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A large snake that thrives in swamps.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3538    # royal_sea_snake_attack
block_anim = 3539     # royal_sea_snake_defend
death_anim = 3540     # royal_sea_snake_death
death_anim_ticks = 4
extra_anims = {'royal_sea_snake_mother_defend': 4038, 'royal_sea_snake_mother_death': 4039, 'royal_sea_snake_mother_attack': 4040, 'royal_sea_snake_mother_ranged_attack': 4041}   # db — review for spec use

drops = {
    "always": [
        # {"obj": None},  # VERIFY unresolved: wiki name 'Snake hide (swamp)'
        {"obj": "obj.bones"},   # wiki
    ],
}
