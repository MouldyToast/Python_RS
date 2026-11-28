# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ancient Zygomite."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [7797]
attack_rate = 4                # cache param_14
attack_style = 'magical melee, magical ranged'        # wiki
# max_hit above is first of wiki "9 (melee), 10 (ranged)" (multi-style)   VERIFY
respawn = 30                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 40)   # wiki
stats = {"attack": 80, "strength": 80, "defence": 80, "hitpoints": 150, "magic": 80, "ranged": 80}   # wiki
bonuses = {"attbns": 50, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 20, "dcrush": 20, "dmagic": 30, "dlight": 30, "dstandard": 30, "dheavy": 30}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 154.0, "category": 'Mutated Zygomites', "masters": ['chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
xp_bonus = 2.5   # wiki
examine = 'Not in the ground anymore! It looks a little wobbly.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3326    # zygomite_attack
block_anim = 3325     # zygomite_defend
death_anim = 3327     # zygomite_death
death_anim_ticks = 3
