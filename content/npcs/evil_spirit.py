# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Evil spirit."""
template = "melee"
npc_ids = [625]
max_hit = 28                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 30)   # wiki
stats = {"attack": 170, "strength": 146, "defence": 100, "hitpoints": 90, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'The pun was intended.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2804    # spirit_attack
block_anim = 2806     # spirit_parry
death_anim = 2805     # spirit_death
death_anim_ticks = 3

drops = {
    "always": [
        {"obj": "obj.ashes"},   # cache param_46 (= wiki)
    ],
}
