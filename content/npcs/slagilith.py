# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Slagilith."""
template = "melee"
npc_ids = [1362, 6385]
max_hit = 13                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 40)   # wiki
stats = {"attack": 60, "strength": 120, "defence": 75, "hitpoints": 60, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 10, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 50, "dslash": 50, "dcrush": 5, "dmagic": 5, "dlight": 50, "dstandard": 50, "dheavy": 50}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = 3.0   # wiki
examine = 'This monster totally rocks!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1750    # rock_attack
block_anim = 1751     # rock_parry
death_anim = 1752     # rock_death
death_anim_ticks = 2
extra_anims = {'rock_avatar_attack': 1840, 'rock_avatar_death': 1841, 'rock_avatar_block': 1842, 'rock_avatar_archer_attack': 1843, 'rock_avatar_mage_attack': 1844}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.adamantite_ore"},   # wiki
        {"obj": "obj.uncut_diamond"},   # wiki
        {"obj": "obj.uncut_ruby"},   # wiki
    ],
}
