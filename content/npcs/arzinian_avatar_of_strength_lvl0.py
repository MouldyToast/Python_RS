# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Arzinian Avatar of Strength."""
template = "melee"
npc_ids = [1227]
max_hit = 14                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 150, "strength": 130, "defence": 120, "hitpoints": 200, "magic": 0, "ranged": 0}   # wiki
xp_bonus = 5.0   # wiki
examine = 'It is the avatar of the Arzinian Being of Bordanzan, representing strength.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1840    # rock_avatar_attack
block_anim = 1842     # rock_avatar_block
death_anim = 1841     # rock_avatar_death
death_anim_ticks = 3
extra_anims = {'rock_avatar_archer_attack': 1843, 'rock_avatar_mage_attack': 1844}   # db — review for spec use
