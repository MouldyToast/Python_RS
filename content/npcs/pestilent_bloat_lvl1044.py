# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Pestilent Bloat."""
template = "ranged"
npc_ids = [10813]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 1                # cache param_14
attack_style = 'ranged'        # wiki
# max_hit above is first of wiki "20 (Flies), 80 (Stomp)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 250, "strength": 340, "defence": 100, "hitpoints": 2400, "magic": 150, "ranged": 180}   # wiki
bonuses = {"attbns": 150, "strbns": 82, "amagic": 0, "mbns": 0, "arange": 180, "rngbns": 4, "dstab": 40, "dslash": 20, "dcrush": 40, "dmagic": 600, "dlight": 800, "dstandard": 800, "dheavy": 800}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 85.0   # wiki
examine = 'An infinite mass of decay and death.'   # wiki

drops = {
    "always": [
        {"obj": "obj.tob_book_bloat"},   # wiki
    ],
}
