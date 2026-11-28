# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Fox."""
template = "melee"
npc_ids = [3901]
max_hit = 4                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 10                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 25)   # wiki
stats = {"attack": 1, "strength": 20, "defence": 20, "hitpoints": 30, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 30, "strbns": 30, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 30, "dslash": 30, "dcrush": 30, "dmagic": 30, "dlight": 30, "dstandard": 30, "dheavy": 30}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Foxy.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6562    # dog_update_small_dog_attack
block_anim = 6561     # dog_update_small_dog_ready (idle fallback)

# drops VERIFY (scraper): main row skipped, unparseable rarity: "Copper's crimson collar" rarity='Common'
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
}
