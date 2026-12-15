"""Toxic Siphon; weapon-specific handler (TSPS ToxicBlowpipe.SpecialAttack.js)."""

SPECIAL_NAME = "Toxic Siphon"


# ═══════════════════════════════════════════════════════════════════════
# Toxic Siphon uses the blowpipe's loaded dart and rolls before paying
# the shot's costs. TSPS heals for half the rolled damage on impact.
# ═══════════════════════════════════════════════════════════════════════

def attack(server, equipment, npc_combat, session, st, npc,
           spec, weapon_id, tick):
    from api.combat.combat_scripts.combat_pvn import swing_ranged
    equip_ctx = getattr(getattr(server, "combat_system", None), "equip_ctx", None)
    return swing_ranged(equipment, npc_combat, session, st, npc, tick,
                        equip_ctx=equip_ctx, pipe_special=True)
