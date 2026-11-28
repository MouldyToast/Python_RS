# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Witch's experiment (hard)."""
template = "melee"
npc_ids = [6333]
max_hit = 4                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 54, "strength": 30, "defence": 19, "hitpoints": 63, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Looks unnatural.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 255     # skavid_attack
block_anim = 256      # skavid_block
death_anim = 258      # skavid_death
death_anim_ticks = 1

drops = {
    "always": [
        {"obj": "obj.wolf_bones"},   # wiki
    ],
}
