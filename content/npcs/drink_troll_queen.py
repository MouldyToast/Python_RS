# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Drink troll queen — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [15175]
spell = "fire_wave"          # inferred: wiki max_hit=21        VERIFY
max_hit = 21                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 50)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 155, "hitpoints": 315, "magic": 205, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": -63, "dlight": 100, "dstandard": 50, "dheavy": 100}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
examine = 'The drink troll society is much more complicated than anticipated.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3991    # swan_queen_attack
block_anim = 3990     # swan_queen_defend
death_anim = 3993     # swan_queen_death
death_anim_ticks = 4

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.beer"},   # wiki
    ],
}
