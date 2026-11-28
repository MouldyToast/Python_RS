# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dagannoth mother (hard)."""
template = "ranged"
npc_ids = [6304]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 4                # wiki attack_speed
attack_style = 'stab, ranged'        # wiki
# max_hit above is first of wiki "20 (Stab), 12×2 (Ranged)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 35)   # wiki
stats = {"attack": 186, "strength": 186, "defence": 81, "hitpoints": 240, "magic": 1, "ranged": 120}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 150, "dslash": 150, "dcrush": 150, "dmagic": 50, "dlight": 50, "dstandard": 50, "dheavy": 50}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 252.0, "category": 'Dagannoth', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 12.5   # wiki
examine = 'A horror from the ocean depths...'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1341    # horror_dagannoth_attack
block_anim = 1340     # horror_dagannoth_defend
death_anim = 1342     # horror_dagannoth_death
death_anim_ticks = 3
extra_anims = {'horror_dagannoth_rangeattack': 1343}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
}
