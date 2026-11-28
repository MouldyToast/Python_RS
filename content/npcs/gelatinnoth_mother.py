# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Gelatinnoth Mother."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [4884, 4885, 4886, 4887, 4889, 6373, 6374, 6375, 6376, 6378]
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged, magic, stab'        # wiki
# max_hit above is first of wiki "9 (melee), 20x2 (ranged/magic)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 78, "strength": 78, "defence": 81, "hitpoints": 240, "magic": 1, "ranged": 50}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 150, "dslash": 150, "dcrush": 150, "dmagic": 50, "dlight": 50, "dstandard": 50, "dheavy": 50}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
xp_bonus = 7.5   # wiki
examine = 'Deadly AND fruity!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1341    # horror_dagannoth_attack
block_anim = 1340     # horror_dagannoth_defend
death_anim = 1342     # horror_dagannoth_death
death_anim_ticks = 3
extra_anims = {'horror_dagannoth_rangeattack': 1343}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki  VERIFY: cache param_46=white_berries
        # cache param_46=white_berries not in wiki 100% rows — wiki emitted, VERIFY
    ],
}
