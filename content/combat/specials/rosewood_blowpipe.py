"""Rapid Burst; weapon-specific handler (TSPS RosewoodBlowpipe.SpecialAttack.js)."""

SPECIAL_NAME = "Rapid Burst"


def attack(server, equipment, npc_combat, session, st, npc,
           spec, weapon_id, tick):
    from api.combat.combat_scripts.combat_pvn import swing_ranged
    return swing_ranged(equipment, npc_combat, session, st, npc, tick, rapid_burst=spec)
