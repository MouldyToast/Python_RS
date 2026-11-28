# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Radiant sanguisphera — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [12370]
spell = "wind_strike"          # inferred: wiki max_hit=1        VERIFY
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magic'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 20, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A moving ball of goo.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1789    # cave_slime_attack
block_anim = 1791     # cave_slime_defend
death_anim = 1792     # cave_slime_death
death_anim_ticks = 2

drops = {
    "always": [
        {"obj": "obj.dt2_scar_maze_2_blood_fibre_white"},   # cache param_46 (= wiki)
    ],
}
