# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Flambeed (hard)."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [6309]
attack_rate = 4                # wiki attack_speed
attack_style = 'crush, magic'        # wiki
# max_hit above is first of wiki "25 (melee), ? (magic)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 50)   # wiki
stats = {"attack": 240, "strength": 240, "defence": 75, "hitpoints": 255, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 100, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 50, "dslash": 50, "dcrush": 5, "dmagic": 5, "dlight": 50, "dstandard": 30, "dheavy": 50}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = 12.5   # wiki
examine = 'Will give you a beating as well as indigestion.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1750    # rock_attack
block_anim = 1751     # rock_parry
death_anim = 1752     # rock_death
death_anim_ticks = 2
extra_anims = {'rock_avatar_attack': 1840, 'rock_avatar_death': 1841, 'rock_avatar_block': 1842, 'rock_avatar_archer_attack': 1843, 'rock_avatar_mage_attack': 1844}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.cake"},   # cache param_46 (= wiki)
    ],
}
