# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Vasa Nistirio."""
template = "ranged"
npc_ids = [7566, 7567]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 3                # cache param_14
attack_style = 'magic, ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 262, "hitpoints": 450, "magic": 345, "ranged": 345}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 100, "rngbns": 0, "dstab": 170, "dslash": 190, "dcrush": 40, "dmagic": 400, "dlight": 40, "dstandard": 40, "dheavy": 30}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 10.0   # wiki
examine = 'A former High Priest, fused with the rock and bound to the dark crystals.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7410    # vasa_attack
block_anim = 7416     # vasa_idle (idle fallback)
death_anim = 7415     # vasa_death
death_anim_ticks = 3
extra_anims = {'vasa_spawn': 7408, 'vasa_stun_spawn': 7409, 'vasa_heal_spawn': 7412}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.raids_vasanistirio_book"},   # wiki
        {"obj": "obj.raids_vial_overload_strong_4"},   # wiki
        {"obj": "obj.raids_endarkened_juice", "count": 5},   # wiki
        {"obj": "obj.raids_vial_xericaid_strong_4", "count": 2},   # wiki
        {"obj": "obj.raids_vial_twisted_strong_4", "count": 2},   # wiki
    ],
}
