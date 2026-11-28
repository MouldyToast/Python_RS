# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Arzinian Avatar of Magic — spell caster."""
template = "spell_caster"
npc_ids = [1234]
spell = "wind_blast"          # inferred: wiki max_hit=13        VERIFY
max_hit = 13                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 10, "strength": 90, "defence": 120, "hitpoints": 100, "magic": 120, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 80, "dslash": 80, "dcrush": 80, "dmagic": 20, "dlight": 15, "dstandard": 15, "dheavy": 15}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = 2.5   # wiki
examine = 'It is the avatar of the Arzinian Being of Bordanzan, representing magic.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1840    # rock_avatar_attack
block_anim = 1842     # rock_avatar_block
death_anim = 1841     # rock_avatar_death
death_anim_ticks = 3
extra_anims = {'rock_avatar_archer_attack': 1843, 'rock_avatar_mage_attack': 1844}   # db — review for spec use
