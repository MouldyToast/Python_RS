# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Giant snail."""
# classification: wiki attack_style override ('ranged')
template = "ranged"
npc_ids = [5629]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 13                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 45)   # wiki
stats = {"attack": 30, "strength": 30, "defence": 75, "hitpoints": 150, "magic": 30, "ranged": 110}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Euew.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3723    # templetrek_giant_snail_attack
block_anim = 3726     # templetrek_giant_snail_defend
death_anim = 3727     # templetrek_giant_snail_death
death_anim_ticks = 6
extra_anims = {'templetrek_giant_snail_slime_attack': 3724}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.templetrek_snail_shell"},   # cache param_46 (no wiki 100% section)
    ],
    "main": {
        "total": 50,
        "entries": [
            {"obj": "obj.templetrek_snail_shell", "weight": 49, "count": 1},   # wiki
            {"obj": "obj.dorgesh_snail_shell", "weight": 1, "count": 1},   # wiki
        ],
    },
}
