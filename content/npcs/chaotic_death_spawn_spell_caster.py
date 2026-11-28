# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Chaotic death spawn — spell caster."""
template = "spell_caster"
npc_ids = [7649]
spell = "fire_strike"          # inferred: wiki max_hit=7        VERIFY
max_hit = 7                    # wiki
attack_rate = 3                # cache param_14
attack_style = 'magic'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 380, "strength": 1, "defence": 70, "hitpoints": 50, "magic": 380, "ranged": 380}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A chaotic death spawn.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1540    # demon_spawn_attack
block_anim = 1542     # demon_spawn_parry
death_anim = 1541     # demon_spawn_death
death_anim_ticks = 1
extra_anims = {'demon_spawn_spotanim': 1543}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.ashes"},   # wiki  VERIFY: cache param_46=fiendish_ashes
        # cache param_46=fiendish_ashes not in wiki 100% rows — wiki emitted, VERIFY
    ],
}
