"""
content/skills/farming/leprechaun_storage.py — Tool Leprechaun storage
read/write.

This is the ONLY module that touches the 24 storage varbits. Two of the
parent varps carry live engine state (spellbook on 439, bank filler mode
on 967), so every access goes through masked set_varbit / get_varbit on
session.varps — never set_varp.

This module NEVER flushes. Callers write, then flush + send once per
interaction, so a batch of writes rides a single packet burst and the
client re-renders the whole interface once (the CS2 vartransmit model —
see the handoff §5.3). The send loop the callers use is the standard one:

    for prot, payload, desc in session.varps.flush_changed():
        pkt = session.packet_writer.send_raw(prot, payload, context=desc)
        session.writer.write(pkt)

(identical to music_plugin._play_track / bank.py).
"""

import logging

from content.skills.farming import leprechaun_defs as ld

logger = logging.getLogger("rsprox.farming.leprechaun")


def _clamp(n, cap):
    if n < 0:
        return 0
    return cap if n > cap else n


# ── counted kinds: the one helper pair (getstored 1063) ────────────────

def stored_get(session, kind):
    """Reconstruct the stored count for a counted kind.

    Faithful to getstored (1063): no clamping on read. Reads only —
    unknown-kind lookups raise KeyError, which is the failure we want.
    """
    pv = session.varps
    value = 0
    offset = 0
    for vid, width in ld.PACK[kind]:
        value |= (pv.get_varbit(vid) & ((1 << width) - 1)) << offset
        offset += width
    return value


def stored_set(session, kind, n):
    """Write the stored count for a counted kind, clamped to its cap.

    Masked writes only — safe on the shared varps. Returns the value
    actually stored (post-clamp). Does NOT flush; the caller flushes once.
    """
    pv = session.varps
    n = _clamp(n, ld.CAP[kind])
    offset = 0
    for vid, width in ld.PACK[kind]:
        pv.set_varbit(vid, (n >> offset) & ((1 << width) - 1))
        offset += width
    return n


def stored_add(session, kind, delta):
    """Convenience: stored_set(session, kind, stored_get(...) + delta).
    Returns (stored_before, stored_after)."""
    before = stored_get(session, kind)
    after = stored_set(session, kind, before + delta)
    return before, after


# ── SPECIAL slot: watering can (charge index, not a count) ─────────────

def wateringcan_get(session):
    """Return (obj_id_or_None, enum_key). enum_key 0 == empty slot."""
    key = session.varps.get_varbit(ld.VARBIT_WATERINGCAN)
    if key <= 0:
        return None, 0
    return ld.WATERING_CAN_LADDER.get(key), key


def wateringcan_store(session, obj_id):
    """Store a specific can by its obj id. Returns True if `obj_id` is a
    known can, False otherwise (caller then refuses the deposit)."""
    key = ld.WATERING_CAN_KEY.get(obj_id)
    if key is None:
        return False
    session.varps.set_varbit(ld.VARBIT_WATERINGCAN, key)
    return True


def wateringcan_clear(session):
    session.varps.set_varbit(ld.VARBIT_WATERINGCAN, 0)


# ── SPECIAL slot: secateurs type flag ──────────────────────────────────

def secateurs_is_fairy(session):
    return session.varps.get_varbit(ld.VARBIT_FAIRYSECATEURS) == 1


def secateurs_display_obj(session):
    return (ld.OBJ_FAIRY_SECATEURS if secateurs_is_fairy(session)
            else ld.OBJ_SECATEURS)


def secateurs_set_fairy(session, fairy):
    """Set the stored-type flag. NOTE: this does not enforce the
    no-mixing rule — the store handler (step 7) checks the existing count
    and refuses a type change while a different type is stored."""
    session.varps.set_varbit(ld.VARBIT_FAIRYSECATEURS, 1 if fairy else 0)


# ── SPECIAL slot: bottomless compost bucket (type + charge) ────────────

def bottomless_get(session):
    """Return (obj_id_or_None, type_val, charge). type_val 0 == nothing
    stored; 1 == empty; > 1 == filled. charge is the compost quantity."""
    pv = session.varps
    t = pv.get_varbit(ld.VARBIT_BOTTOMLESS_TYPE)
    q = pv.get_varbit(ld.VARBIT_BOTTOMLESS_QTY)
    if t <= 0:
        return None, 0, 0
    obj = ld.OBJ_BOTTOMLESS_EMPTY if t == 1 else ld.OBJ_BOTTOMLESS_FILLED
    return obj, t, q


def bottomless_set(session, type_val, charge=0):
    pv = session.varps
    pv.set_varbit(ld.VARBIT_BOTTOMLESS_TYPE, type_val & 0x7)
    pv.set_varbit(ld.VARBIT_BOTTOMLESS_QTY, charge & 0x3FFF)


def bottomless_clear(session):
    bottomless_set(session, 0, 0)


# ── quantity selector (varbit 7792) ────────────────────────────────────

def selected_quantity_mode(session):
    """Raw mode 0..3  (0=1, 1=5, 2=All, 3=X)."""
    return session.varps.get_varbit(ld.VARBIT_SELECTEDQUANTITY)


def set_selected_quantity_mode(session, mode):
    session.varps.set_varbit(ld.VARBIT_SELECTEDQUANTITY, mode & 0x3)
