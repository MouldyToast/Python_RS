__all__ = [
    "apply_incoming_hits",
]

import random

from api.config import refs
from api.combat.combat_commons import (
    HEADBAR_HEALTH_30, HEADBAR_SEGMENTS, HITMARK_REGULAR_DAMAGE,
    HITMARK_ZERO_DAMAGE, HitType, PLAYER_HIT_SOUND_DELAY,
    SYNTH_HUMAN_BLOCK_1, SYNTH_HUMAN_HITS,
)
from api.combat.combat_formulas.prayer_bonuses import (
    VARBIT_PROTECT_MAGIC, VARBIT_PROTECT_MELEE, VARBIT_PROTECT_MISSILES,
)
from api.combat.death.player_death import player_death
from api.player_output.output import _msg, _synth_sound
from api.stats.stats import STAT_HITPOINTS, STAT_PRAYER, _send_stat, base_level
from api.combat.combat_weapon.special_attack_registry import registry_for
from api.combat.combat_weapon.combat_equipment import WEARPOS_LEFTHAND

VARBIT_REDEMPTION = 4120

# Protection prayers vs NPCs (rsmod StandardPlayerHitModifier:
# isFromPlayer=false -> 100% reduction). TYPELESS is deliberately
# absent (rsmod HitType.Typeless -> false).
_PROTECT_VARBIT = {
    HitType.MELEE: VARBIT_PROTECT_MELEE,
    HitType.RANGED: VARBIT_PROTECT_MISSILES,
    HitType.MAGIC: VARBIT_PROTECT_MAGIC,
}


def apply_incoming_hits(server, session, st, tick):
    """Land NPC hits on the player — OpenRune StandardPlayerHitProcessor.

    A hit whose source NPC has since died is INVALIDATED (isValid —
    kill the NPC before its hit lands and the splat never appears).
    Damage caps at remaining HP. Defend sound at landing (random
    human_hit_1..4 for damage, human_block_1 for a zero, delay 20).
    Death is queued at exactly 0 HP."""
    if not st.incoming_hits:
        return
    world = server.npc_world
    remaining = []
    for hit in st.incoming_hits:
        if tick < hit.land_tick:
            remaining.append(hit)
            continue
        npc = world.get(hit.source_index)
        if npc is None or npc.dead or npc.hp <= 0:
            continue                    # source died — hit fizzles
        # Protection prayers — 100% reduction vs NPCs, checked at
        # LANDING (rsmod queueImpactHit semantics; a documented
        # deviation from OpenRune's queue-time default so prayer
        # flicking reacts to attack animations — the real-OSRS Jad
        # mechanic). Covers all three NvP paths: melee swing,
        # projectile swing, and boss-spec hits.
        _pv = _PROTECT_VARBIT.get(hit.hit_type)
        if _pv is not None and session.varps.get_varbit(_pv):
            hit.damage = 0
        damage = hit.damage
        if getattr(session, "god_mode", False):
            damage = 0
        elif damage > 0:
            shield = session.worn[WEARPOS_LEFTHAND]
            modifier = registry_for(server).effects(shield[0]).incoming_damage if shield else None
            if modifier:
                damage = modifier(session, damage)
            damage = min(damage, session.hp)
        session.hp -= damage
        pis = session.player_info_state
        splat = (HITMARK_REGULAR_DAMAGE if damage > 0
                 else HITMARK_ZERO_DAMAGE)
        pis.pending_hitsplats.append((splat, damage, 0))
        fill = session.hp * HEADBAR_SEGMENTS // session.max_hp
        pis.pending_headbar = (HEADBAR_HEALTH_30, fill)
        _synth_sound(session,
                     random.choice(SYNTH_HUMAN_HITS) if damage > 0
                     else SYNTH_HUMAN_BLOCK_1,
                     delay=PLAYER_HIT_SOUND_DELAY)
        _, centi = session.stats[STAT_HITPOINTS]
        _send_stat(session, STAT_HITPOINTS, session.hp, centi // 100)
        # ── Vengeance ─────────────────────────────────────────────
        # Reflects 75% of damage back to the attacker (NPC). Fires
        # once then clears. OpenRune vengeance modifier.
        if damage > 0 and getattr(session, "vengeance_active", False):
            session.vengeance_active = False
            reflect = int(damage * 0.75)
            if reflect > 0 and npc is not None and not npc.dead:
                npc.hp = max(0, npc.hp - reflect)
                from api.player_output.output import mes
                mes(session, "Taste vengeance!")
        if (damage > 0 and 0 < session.hp
                and session.hp * 10 < session.max_hp
                and session.varps.get_varbit(VARBIT_REDEMPTION)):
            prayer, prayer_xp = session.stats[STAT_PRAYER]
            if prayer > 0:
                heal = base_level(session.stats, STAT_PRAYER) // 4
                session.hp = min(session.max_hp, session.hp + heal)
                session.stats[STAT_PRAYER] = [0, prayer_xp]
                _send_stat(session, STAT_PRAYER, 0, prayer_xp // 100)
                _send_stat(session, STAT_HITPOINTS, session.hp,
                           centi // 100)
                pis.pending_headbar = (
                    HEADBAR_HEALTH_30,
                    session.hp * HEADBAR_SEGMENTS // session.max_hp)
                session.varps.set_varp(refs.varps.prayer0, 0)
                session.varps.set_varbit(refs.varbits.quickprayer_active, 0)
                session.prayer_drain_counter = 0
                if (pis.overhead_icon is not None
                        and 0 <= pis.overhead_icon <= 5):
                    pis.overhead_icon = None
                    pis.needs_appearance = True
                _msg(session, "Your Redemption prayer heals you.")
        if damage > 0 and session.hp > 0:
            # Wiki-poisonous NPCs — per-NPC card
            # poisonous={"damage": N} via Sitting D file_cards.
            # Attempt on every damaging hit (OpenRune Effect.Poison
            # default odds); try_poison's no-downgrade rule is the
            # limiter. Lazy import: this module must not depend on
            # the toxin package at import time.
            from api.mechanics.toxins.player_poison import (
                try_poison_from_npc)
            try_poison_from_npc(server, session, npc, tick)
        if session.hp <= 0:
            player_death(session, st)
            remaining = []              # a fresh life owes nothing
            break
    st.incoming_hits = remaining
