# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Well-armed Foe."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [7751]
attack_rate = 4                # default
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 500, "strength": 420, "defence": 500, "hitpoints": 1500, "magic": 1, "ranged": 1}   # wiki
bonuses = {"dstab": 275, "dslash": 275, "dcrush": 275, "dmagic": 900}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A very dangerous and well-armed foe.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5507    # skeleton_update_giant_vary3_attack
block_anim = 5508     # skeleton_update_giant_vary3_defend
death_anim = 5509     # skeleton_update_giant_vary3_death
death_anim_ticks = 9

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
}
