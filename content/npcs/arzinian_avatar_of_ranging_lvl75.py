# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Arzinian Avatar of Ranging."""
template = "ranged"
npc_ids = [1232]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 9                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 10, "strength": 40, "defence": 75, "hitpoints": 70, "magic": 0, "ranged": 75}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 5, "dstab": 10, "dslash": 10, "dcrush": 10, "dmagic": 40, "dlight": 15, "dstandard": 15, "dheavy": 15}   # wiki (cache params win at runtime until file-first refactor)
examine = 'It is the avatar of the Arzinian Being of Bordanzan, representing ranging.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1840    # rock_avatar_attack
block_anim = 1842     # rock_avatar_block
death_anim = 1841     # rock_avatar_death
death_anim_ticks = 3
extra_anims = {'rock_avatar_archer_attack': 1843, 'rock_avatar_mage_attack': 1844}   # db — review for spec use
