# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Reef snake."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [15499]
attack_rate = 5                # cache param_14
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"defence": 100, "hitpoints": 160, "magic": 100, "ranged": 170}   # wiki
bonuses = {"dstab": 120, "dslash": 120, "dcrush": 120, "dmagic": 100}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A very big piece of angry spaghetti.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4040    # royal_sea_snake_mother_attack
block_anim = 4038     # royal_sea_snake_mother_defend
death_anim = 4039     # royal_sea_snake_mother_death
death_anim_ticks = 2
extra_anims = {'royal_sea_snake_mother_ranged_attack': 4041}   # db — review for spec use
