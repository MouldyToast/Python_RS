# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Crystalline Wolf."""
template = "melee"
npc_ids = [9031]
max_hit = 8                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 106, "strength": 66, "defence": 22, "hitpoints": 52, "magic": 22, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "A little too scary to be man's best friend."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6559    # dog_update_wolf_attack
block_anim = 6557     # dog_update_wolf_defend
death_anim = 6558     # dog_update_wolf_death
death_anim_ticks = 5
extra_anims = {'dog_update_wolf_death_quick': 8335}   # db — review for spec use

# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Raw paddlefish' rarity='Common'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Weapon frame' rarity='Common'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Teleport crystal (The Gauntlet)' rarity='Uncommon'
drops = {
    "always": [
        # {"obj": None},  # VERIFY unresolved: wiki name 'Crystal shards (The Gauntlet)'
    ],
}
