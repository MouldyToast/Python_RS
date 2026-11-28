# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Vorkath — BOSS. TODO: port from OpenRune (content/bosses/... sitting 6)."""
template = "boss"
npc_ids = [8060]
attack_style = 'slash, magic, ranged, dragonfire'        # wiki
# max_hit above is first of wiki "30 (Magic), 28 (Ranged), 32 (Melee), 72 (Dragonfire), 121 (Dragonfire Bomb/Special)" (multi-style)   VERIFY
aggressive = False             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("fire", 40)   # wiki
stats = {"attack": 560, "strength": 268, "defence": 164, "hitpoints": 460, "magic": 148, "ranged": 268}   # wiki
bonuses = {"attbns": 14, "strbns": 0, "amagic": 148, "mbns": 0, "arange": 96, "rngbns": 0, "dstab": 66, "dslash": 126, "dcrush": 126, "dmagic": 204, "dlight": 80, "dstandard": 80, "dheavy": 80}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 460.0, "category": 'Blue Dragons, Zombies, Bosses', "masters": ['turael', 'spria', 'mazchna', 'vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": True, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
poisonous = {"damage": None}   # wiki — damage unknown   VERIFY
examine = "This won't be fun."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7951    # ds2_vorkath_attack_melee
block_anim = 7954     # ds2_vorkath_defend_up
death_anim = 7949     # ds2_vorkath_death
death_anim_ticks = 7
extra_anims = {'ds2_vorkath_spawn': 7950, 'ds2_vorkath_ranged': 7952, 'ds2_vorkath_stomp': 7953, 'ds2_vorkath_defend_idle': 7955, 'ds2_vorkath_defend_down': 7956, 'ds2_vorkath_ranged_up': 7960}   # db — review for spec use

# Uncomment when hand-writing the spec (api/bosses lands at sitting 3):
# from api.bosses.dsl.boss_dsl import boss, ability, phase, weighted
# from api.bosses.spec.effect import Anim, Hit, Projectile
# from api.bosses.spec.condition import WithinMeleeRange
# from api.bosses.spec.damage_expr import Roll
#
# spec = boss(...)
spec = None  # boss stub — routes legacy until hand-written (startup INFO)
