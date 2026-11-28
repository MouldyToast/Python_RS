# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Arzinian Avatar of Ranging."""
template = "ranged"
npc_ids = [1230]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 17                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 20, "strength": 110, "defence": 130, "hitpoints": 200, "magic": 0, "ranged": 140}   # wiki
xp_bonus = 5.0   # wiki
examine = 'It is the avatar of the Arzinian Being of Bordanzan, representing ranging.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1840    # rock_avatar_attack
block_anim = 1842     # rock_avatar_block
death_anim = 1841     # rock_avatar_death
death_anim_ticks = 3
extra_anims = {'rock_avatar_archer_attack': 1843, 'rock_avatar_mage_attack': 1844}   # db — review for spec use
