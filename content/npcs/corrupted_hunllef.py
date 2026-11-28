# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Corrupted Hunllef — spell caster."""
template = "spell_caster"
npc_ids = [9035, 9036, 9037]
spell = "fire_wave"          # inferred: wiki max_hit=68        VERIFY
max_hit = 68                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'magic, ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 240, "strength": 240, "defence": 240, "hitpoints": 1000, "magic": 240, "ranged": 240}   # wiki
bonuses = {"attbns": 90, "strbns": 112, "amagic": 90, "mbns": 112, "arange": 90, "rngbns": 112, "dstab": 20, "dslash": 20, "dcrush": 20, "dmagic": 20, "dlight": 20, "dstandard": 20, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 45.0   # wiki
examine = 'A deadly predator formed from crystal.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8420    # hunllef_attack_melee
block_anim = 8417     # hunllef_ready (idle fallback)
death_anim = 8421     # hunllef_death_part_a
death_anim_ticks = 4
extra_anims = {'hunllef_attack_special': 8418, 'hunllef_attack_ranged': 8419, 'hunllef_death_part_b': 8422, 'hunllef_tornado_proj': 8423, 'hunllef_tornado_proj_short': 8424, 'hunllef_spawn': 8753, 'hunllef_attack_transition_magic': 8754, 'hunllef_attack_transition_ranged': 8755, 'hunllef_projectile_ranged': 8756, 'hunllef_projectile_magic': 8757, 'hunllef_attack_transition_magic_lowprio': 11869, 'hunllef_attack_transition_ranged_lowprio': 11870}   # db — review for spec use

drops = {
    "always": [
        # {"obj": None},  # VERIFY unresolved: wiki name 'Nothing'
    ],
}
