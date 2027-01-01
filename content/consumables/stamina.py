"""Stamina effects and the Ring of endurance share one replaceable expiry."""
from datetime import UTC, datetime

from api.account.character.persistence_registry import PersistenceSegment
from api.combat.combat_weapon.combat_equipment import WEARPOS_RING
from api.config.refs import varbits
from api.player_output.output import _synth_sound
from api.player_output.ui_api import mes
from api.script.script_dsl import on_op_held, on_op_held_u, on_op_worn, on_wearpos_change
from api.stats.run_energy import ENDURANCE_CHARGES, ENDURANCE_RING
from api.stats.stats import add_run_energy
from content.consumables.consumable_defs import POTIONS
from engine.game.inv import _get_inv, inv_send
from engine.game.item import item_meta, item_stack
from engine.game.player_queue import cancel_action, process_tick_actions, queue_at_tick, tick_action_deadline

_ACTIVE = varbits.stamina_active
_EMPTY = 24735
_RINGS = (_EMPTY, 24844, ENDURANCE_RING)
_CHARGES = {
    obj: doses * (2 if potion.effect == "extended_stamina" else 1)
    for potion in POTIONS if potion.effect in ("stamina", "extended_stamina")
    for doses, obj in enumerate(potion.ids, 1)
}


def _charges(ring):
    return (item_meta(ring) or {}).get(ENDURANCE_CHARGES, 0)


def _with_charges(ring, charges):
    meta = dict(item_meta(ring) or {})
    if charges > 0:
        meta[ENDURANCE_CHARGES] = charges
        return item_stack(ENDURANCE_RING, 1, meta)
    meta.pop(ENDURANCE_CHARGES, None)
    return item_stack(_EMPTY, 1, meta)


def _charge(session, first_slot, second_slot, second_obj, **_):
    inv = _get_inv(session)
    ring = inv[first_slot]
    old = _charges(ring)
    added = min(1000 - old, _CHARGES[second_obj])
    if added <= 0:
        mes(session, "Your ring of endurance cannot hold any more charges.")
        return
    inv[second_slot] = None
    inv[first_slot] = _with_charges(ring, old + added)
    inv_send(session, inv)
    mes(session, f"You load your Ring of endurance with {added} charge{'s' if added != 1 else ''}. "
                 f"It now has {old + added:,} charges.")


def _check(session, slot=None, wearpos=None, **_):
    ring = session.worn[wearpos] if wearpos is not None else _get_inv(session)[slot]
    mes(session, f"Your Ring of endurance is charged with {_charges(ring):,} charges.")


def _uncharge(session, slot, **_):
    inv = _get_inv(session)
    inv[slot] = _with_charges(inv[slot], 0)
    inv_send(session, inv)
    mes(session, "You discharge your ring of endurance. The stamina is lost.")
    _check(session, slot)


def _display(session, remaining):
    session.varps.set_varbit(_ACTIVE, int(remaining > 0))
    session.varps.set_varbit(varbits.stamina_duration, (remaining + 9) // 10)


def _expire(session):
    session.stamina_ring = None
    _display(session, 0)
    mes(session, "<col=8f4808>Your stamina enhancement has expired.</col>")
    _synth_sound(session, 3424)


def apply_stamina(session, tick, duration=200, ring=None, warned=False):
    session.stamina_ring = ring
    session.stamina_warned = warned
    queue_at_tick(session, _ACTIVE, tick + duration, _expire)
    _display(session, duration)


def drink_stamina(session, tick, *, doses=1):
    ring = session.worn[WEARPOS_RING]
    doubled = ring and ring[0] == ENDURANCE_RING
    if doubled:
        mes(session, "Your Ring of endurance doubles the duration of your stamina potion's effect.")
        left = _charges(ring) - doses
        ring = session.worn[WEARPOS_RING] = _with_charges(ring, left)
        if left <= 0:
            inv_send(session, session.worn)
            mes(session, "Your ring of endurance has run out of charges.")
    multiplier = doses * (2 if doubled else 1)
    add_run_energy(session, 20 * multiplier)
    apply_stamina(session, tick, 200 * multiplier, ring if doubled else None)


def cape_stamina(session, tick):
    today = datetime.now(UTC).date().isoformat()
    if getattr(session, "stamina_cape_day", None) == today:
        mes(session, "You have used your stamina boost for today. Try again tomorrow.")
        return False
    session.stamina_cape_day = today
    add_run_energy(session, 100)
    apply_stamina(session, tick, 100)
    mes(session, "You feel reinvigorated.")
    return True


def _check_ring(session, tick):
    # An exhausted ring still owns its dose. A replacement with the same id does not.
    ring = getattr(session, "stamina_ring", None)
    if ring is not None and session.worn[WEARPOS_RING] is not ring:
        session.stamina_ring = None
        remaining = tick_action_deadline(session, _ACTIVE) - tick
        if remaining > 0:
            apply_stamina(session, tick, (remaining + 1) // 2, warned=session.stamina_warned)


def tick_stamina(session, tick):
    if not tick_action_deadline(session, _ACTIVE):
        return
    _check_ring(session, tick)
    remaining = tick_action_deadline(session, _ACTIVE) - tick
    if remaining <= 0:
        process_tick_actions(session, tick, keys=(_ACTIVE,))
        return
    _display(session, remaining)
    if remaining <= 20 and not session.stamina_warned:
        session.stamina_warned = True
        mes(session, "<col=8f4808>Your stamina enhancement is about to expire.</col>")
        _synth_sound(session, 3120, 3)


class Stamina(PersistenceSegment):
    key = "stamina"

    def __init__(self, server):
        self.server = server

    def register(self, bus):
        if registry := getattr(self.server, "persistence_registry", None):
            registry.register(self)
        for ring in _RINGS:
            for potion in _CHARGES:
                on_op_held_u(bus, ring, potion, _charge)
        on_op_held(bus, 3, ENDURANCE_RING, _check)
        on_op_worn(bus, 2, ENDURANCE_RING, _check)
        on_op_held(bus, 4, ENDURANCE_RING, _uncharge)
        on_wearpos_change(bus, self.wear_changed)
        bus.subscribe_unbound("session_engine_login", self.login)

    def wear_changed(self, session, **_):
        _check_ring(session, self.server.tick)

    def save(self, session):
        day = getattr(session, "stamina_cape_day", None)
        remaining = max(0, tick_action_deadline(session, _ACTIVE) - self.server.tick)
        if day or remaining:
            return dict(day=day, ticks=remaining, warned=getattr(session, "stamina_warned", False),
                        doubled=getattr(session, "stamina_ring", None) is not None)

    def load(self, session, data):
        session.saved_stamina = data

    def login(self, session, **_):
        data = vars(session).pop("saved_stamina", {})
        session.stamina_cape_day = data.get("day")
        remaining = data.get("ticks", 0)
        if remaining > 0:
            ring = session.worn[WEARPOS_RING] if data.get("doubled") else None
            apply_stamina(session, self.server.tick, remaining, ring, data.get("warned", False))
        else:
            cancel_action(session, _ACTIVE)
            session.stamina_ring = None
            _display(session, 0)
