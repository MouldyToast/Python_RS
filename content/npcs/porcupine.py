# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Porcupine."""
template = "melee"
npc_ids = [13968]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 20)   # wiki
stats = {"attack": 4, "strength": 5, "defence": 2, "hitpoints": 5, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A spiky fellow.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9097    # npc_boar_combat_melee
block_anim = 12490    # npc_boar_combat_idle_silent (idle fallback)
death_anim = 9098     # npc_boar_combat_death
death_anim_ticks = 3
extra_anims = {'npc_boar_combat_spawn': 9099}   # db — review for spec use

# drops VERIFY (scraper): clue (beginner): unparseable rarity ''
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
}
