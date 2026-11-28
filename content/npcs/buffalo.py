# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Buffalo."""
template = "melee"
npc_ids = [13004]
max_hit = 2                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 6, "strength": 6, "defence": 1, "hitpoints": 20, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -21, "dslash": -21, "dcrush": -21, "dmagic": -21, "dlight": -21, "dstandard": -21, "dheavy": -21}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 20.0, "category": 'Cows', "masters": ['Turael', 'Spria']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'In a world of cows, be a buffalo.'   # wiki

# drops VERIFY (scraper): always row skipped, unparseable rarity: 'Token (Varlamore)' rarity='Varies'
# drops VERIFY (scraper): clue (beginner): unparseable rarity ''
# drops VERIFY (scraper): clue (easy): unparseable rarity ''
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.raw_beef"},   # wiki
    ],
}
