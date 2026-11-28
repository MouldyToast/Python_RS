# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Evil Chicken — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [1870, 6367, 6739]
spell = "fire_wave"          # inferred: wiki max_hit=21        VERIFY
max_hit = 21                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magic'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 126, "hitpoints": 120, "magic": 200, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 3.0, "category": 'Birds', "masters": ['turael', 'spria']}   # wiki
examine = 'A fowl beast.'   # wiki

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.raw_chicken"},   # wiki
        {"obj": "obj.feather", "count": "50..250"},   # wiki
        {"obj": "obj.chickenquest_evil_chicken_egg"},   # wiki
    ],
}
