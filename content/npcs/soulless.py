# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Soulless."""
template = "melee"
npc_ids = [508]
max_hit = 2                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 35                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 13, "strength": 13, "defence": 18, "hitpoints": 24, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A servant to Iban.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 338     # souless_attack
block_anim = 339      # souless_block
death_anim = 340      # souless_death
death_anim_ticks = 1

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
}
