# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Agrith Naar (hard)."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [6327]
attack_rate = 4                # wiki attack_speed
attack_style = 'crush, magic'        # wiki
# max_hit above is first of wiki "21 (Crush), 10 (Magic)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = ['demon']                # wiki
elemental_weakness = ("water", 25)   # wiki
stats = {"attack": 182, "strength": 198, "defence": 82, "hitpoints": 209, "magic": 220, "ranged": 220}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A summoned demon.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4678    # demon_update_attack
block_anim = 4676     # demon_update_defend
death_anim = 4677     # demon_update_death
death_anim_ticks = 6
extra_anims = {'demon_update_fireball_spotanim': 4631, 'demon_update_attack_greater': 4679, 'demon_update_attack_lesser': 4680}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.vile_ashes"},   # cache param_46 (= wiki)
    ],
}
