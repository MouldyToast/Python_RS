"""Shared bank-interface controls used by bankmain, bankside and shared_bank.

Quantity interpretation, the amount dialog, the two shared setting toggles,
item examination and event masks are interface helpers. Item transfers remain
in api.bank; this module imports neither interface implementation.
"""

from api.config import refs
from api.bank.bank_storage import MAX_STACK_SIZE
from api.bank.bank_transactions import VARBIT_WITHDRAW_NOTES
from api.player_output.interfaces import IfEvent
from api.player_output.ui_api import count_dialog, mes
from api.script.script_dsl import on_if_button_id


# symbols/varbit.sym; basevar `bankinsert`, bit 0 — single-bit.
# [clientscript,bankmain_swapinsert_op] writes it client-side.
VARBIT_INSERT_MODE = refs.varbits.bank_insertmode

# ── bank state ────────────────────────────────────────────────────
# symbols/varbit.sym.  Both are CLIENT varbits: the client reads them
# to decide which ops to show ([proc,bankside_drawitem]), so the
# server must read the same values to interpret the click.
VARBIT_QUANTITY_TYPE = refs.varbits.bank_quantity_type        # left-click quantity mode
VARBIT_REQUESTED_QUANTITY = refs.varbits.bank_requestedquantity   # last X entered

# [proc,script2579] — the label the client puts on the default op:
#   0 -> "1"   1 -> "5"   2 -> "10"
#   3 -> tostring(max(1, %bank_requestedquantity))
#   4 -> "All"
_QTY_BY_MODE = {0: 1, 1: 5, 2: 10}

# rsmod uses Int.MAX_VALUE for "All" and lets the transfer clamp.
_ALL = MAX_STACK_SIZE

# Slots to register the op-text handler across. Booths use op2,
# bankers use op3; covering 1-5 also covers deposit-box loc variants.
_OP_SLOTS = (1, 2, 3, 4, 5)


def _leftclick_qty(session):
    """[rsmod resolveLeftClickQty] via [proc,script2579]."""
    mode = session.varps.get_varbit(VARBIT_QUANTITY_TYPE)
    if mode == 3:
        return max(1, session.varps.get_varbit(VARBIT_REQUESTED_QUANTITY))
    if mode == 4:
        return _ALL
    return _QTY_BY_MODE.get(mode, 1)


def _last_x_qty(session):
    """[rsmod resolveLastDepositQty] = max(1, lastQtyInput)."""
    return max(1, session.varps.get_varbit(VARBIT_REQUESTED_QUANTITY))


QUANTITY_MODE_X = 3

_DIALOG_TITLE = "Enter amount:"


def _set_custom_quantity(session, amount):
    """[rsmod BankSettingsScript.selectQuantityX]

        leftClickQtyMode = if (lastQtyInput == 0) One else X

    The zero fallback matters: without it the menu would offer
    "Withdraw-0".
    """
    amount = max(0, int(amount))
    session.varps.set_varbit(VARBIT_REQUESTED_QUANTITY, amount)
    session.varps.set_varbit(VARBIT_QUANTITY_TYPE,
                             0 if amount == 0 else QUANTITY_MODE_X)


def _on_quantity_button(session, mode, op):
    """[rsmod BankSettingsScript quantity_1..all + selectQuantityX]

    The CLIENT has ALREADY set %bank_quantity_type itself —
    [clientscript,bankmain_quantity_op] does `%bank_quantity_type =
    $int6` with no server round trip.  This mirrors it server-side so
    _leftclick_qty reads the same value the menu was drawn from.
    Without it the button highlights, the ops relabel, and the server
    keeps using its stale value.

    Echoing the varbit back is harmless (the client already holds it)
    and is what makes the setting persist: it rides the varps map into
    the save file.
    """
    if mode != QUANTITY_MODE_X:
        session.varps.set_varbit(VARBIT_QUANTITY_TYPE, mode)
        return
    if op == 2:                       # "Set custom quantity"
        count_dialog(session, _DIALOG_TITLE,
                     lambda n, _s=session: _set_custom_quantity(_s, n))
        return
    # Op1 reuses the stored value without prompting.
    _set_custom_quantity(
        session, session.varps.get_varbit(VARBIT_REQUESTED_QUANTITY))


def _on_note_toggle(session):
    """[rsmod BankSettingsScript withdraw_mode_item/note]

    [clientscript,bankmain_itemnote_op] has ALREADY flipped
    %bank_withdrawnotes client-side and relabelled the button.  This
    mirrors it so withdraw() reads the same value the button shows.

    Unlike the quantity buttons — five components, each naming an
    absolute mode — this is one component that toggles, so the server
    flips its own copy and relies on the two staying in step.  They
    do: both start at 0 after VARP_RESET, both flip once per click,
    and the login varp flush pushes the server's value to the client.
    If a second path ever writes this varbit, that assumption breaks.
    """
    current = session.varps.get_varbit(VARBIT_WITHDRAW_NOTES)
    session.varps.set_varbit(VARBIT_WITHDRAW_NOTES, 0 if current else 1)


def _on_swap_insert_toggle(session, op):
    """[rsmod BankSettingsScript.kt:35-36 rearrange_mode_swap/_insert]

    rsmod has two components, one per mode.  Rev 239 merged them into
    the single 12:23 toggle, so the server flips rather than assigning
    — the note-toggle shape, with the same in-step argument.

    [clientscript,bankmain_swapinsert_op] has already written the
    varbit and [proc,bankmain_swapinsert] has already relabelled the
    button.  The .if3's `onop=bankmain_depositall(...)` never runs:
    bankmain_swapinsert rebinds the op at load, and depositall only
    flashes the graphic.
    """
    if op != 1:
        return
    current = session.varps.get_varbit(VARBIT_INSERT_MODE)
    session.varps.set_varbit(VARBIT_INSERT_MODE, 0 if current else 1)


def _examine(session, server, inv, slot):
    """dump.obj `desc=`.  rsmod objExamine."""
    entry = inv[slot] if 0 <= slot < inv.size else None
    if entry is None:
        return
    defs = getattr(server, "entity_defs", None)
    defn = defs.objs.get(entry[0]) if defs is not None else None
    desc = defn.raw.get("desc") if defn is not None else None
    mes(session, desc or "It's an item.")


_WITHDRAW_FIXED = {2: 1, 3: 5, 4: 10}
_OP_EXAMINE_SIDE = 10

# rsmod ClientScripts.mesLayerClose: runClientScript(101, layerMode).
# The clientscript is mode-guarded —
#   if (%meslayermode = $int | %meslayermode <= 0 | $int <= 0)
# — so asking for 11 closes the item search and leaves a count dialog
# (mode 7) alone.  A pending Deposit-X cannot be eaten by this.
CS2_MESLAYER_CLOSE = refs.client_scripts.meslayer_close
MESLAYER_MODE_OBJSEARCH = 11


def _ops(*nums):
    """OR together IfEvent.OpN for each N."""
    mask = 0
    for n in nums:
        mask |= getattr(IfEvent, f"Op{n}")
    return mask


IFACE_BANKMAIN = refs.interfaces.bankmain
COMP_NOTE = refs.components.bankmain_note.child                 # bankmain:note  "Enable/Disable Notes"

# bankmain:swap_insert.  events=2 (Op1) — no grant.  The .if3's
# `onop=bankmain_depositall(...)` is a static default that
# [proc,bankmain_swapinsert] replaces at runtime; that clientscript
# only flashes the graphic and writes nothing.
COMP_SWAP_INSERT = refs.components.bankmain_swap_insert.child

# ── quantity buttons ──────────────────────────────────────────────
# 12:29/31/33/35/37.  ALL FIVE already declare `events=` in
# bankmain.if3 (2 = Op1; 6 = Op1|Op2 on X), so they need NO grant —
# adding one would be the Part 4.2 mistake.
#
# Mode numbers come from [proc,bankmain_quantity_buttons]'s
# if_setonop("bankmain_quantity_op(..., N)", $componentN) calls, read
# against bankmain_init's onload argument order.
COMP_QUANTITY = {
    refs.components.bankmain_quantity1.child: 0,     # quantity1
    refs.components.bankmain_quantity5.child: 1,     # quantity5
    refs.components.bankmain_quantity10.child: 2,     # quantity10
    refs.components.bankmain_quantityx.child: 3,     # quantityx
    refs.components.bankmain_quantityall.child: 4,     # quantityall
}
COMP_QUANTITY_X = refs.components.bankmain_quantityx.child


def register_handlers(bus):
    """Register personal-bank quantity buttons and note toggle."""
    # Quantity buttons.  No grants — all five carry static
    # `events=` in bankmain.if3 already.
    for _child, _mode in COMP_QUANTITY.items():
        on_if_button_id(bus, IFACE_BANKMAIN, _child,
                        lambda session, op=1, _m=_mode, **_:
                            _on_quantity_button(session, _m, op))

    # Notes toggle.  events=2 in bankmain.if3 — no grant.
    on_if_button_id(bus, IFACE_BANKMAIN, COMP_NOTE,
                    lambda session, **_: _on_note_toggle(session))


def register_swap_handler(bus):
    """Register rearrange mode at its original startup position."""
    # Swap/insert toggle.  events=2 in bankmain.if3 — no grant.
    on_if_button_id(bus, IFACE_BANKMAIN, COMP_SWAP_INSERT,
                    lambda session, op=1, **_:
                        _on_swap_insert_toggle(session, op))
