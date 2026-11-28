# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Pestilent Bloat."""
template = "ranged"
npc_ids = [10812]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 1                # cache param_14
attack_style = 'ranged'        # wiki
# max_hit above is first of wiki "8 (Flies), 40 (Stomp)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 100, "strength": 180, "defence": 80, "hitpoints": 1280, "magic": 120, "ranged": 72}   # wiki
bonuses = {"attbns": 60, "strbns": 46, "amagic": 0, "mbns": 0, "arange": 72, "rngbns": 2, "dstab": 10, "dslash": 5, "dcrush": 10, "dmagic": 600, "dlight": 800, "dstandard": 800, "dheavy": 800}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 22.5   # wiki
examine = 'An infinite mass of decay and death.'   # wiki

drops = {
    "always": [
        {"obj": "obj.tob_book_bloat"},   # wiki
    ],
}
