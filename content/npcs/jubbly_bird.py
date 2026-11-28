# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Jubbly bird."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [4863]
attack_rate = 4                # default
attack_style = 'none'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 5, "strength": 5, "defence": 6, "hitpoints": 20, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 8.0}   # wiki
examine = 'A large boisterous bird, a delicacy for ogres.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6800    # jubbly_update_attack
block_anim = 6802     # jubbly_update_defend
death_anim = 6801     # jubbly_update_death
death_anim_ticks = 2

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # wiki
        {"obj": "obj.100_jubbly_meat_raw"},   # wiki
        {"obj": "obj.feather", "count": "15..45"},   # wiki
    ],
}
