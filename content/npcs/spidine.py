# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Spidine."""
template = "melee"
npc_ids = [3602]
max_hit = 5                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 25)   # wiki
stats = {"attack": 37, "strength": 40, "defence": 36, "hitpoints": 35, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = "It's a spider. No, a giant sardine..."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 143     # giantspider_attack
block_anim = 144      # giantspider_block
death_anim = 146      # giantspider_death
death_anim_ticks = 1

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.red_spiders_eggs", "count": "3..6"},   # wiki
    ],
    "main": {
        "total": 20,
        "entries": [
            {"obj": "obj.tol_red_sack", "weight": 3, "count": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.tol_tea", "num": 1, "den": 10},   # wiki
        ],
    },
}
