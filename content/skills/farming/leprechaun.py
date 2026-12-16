"""
leprechaun.py — Tool Leprechaun tool-storage interface.
Repo path: content/skills/farming/leprechaun.py

This is the CONTROLLER for the tool-storage system. It owns the bus
wiring; it holds no game state of its own. The split across the farming
package is:
    leprechaun_defs.py     — data (slot→varbit map, packing, ids, caps)
    leprechaun_storage.py  — engine (stored_get / stored_set + specials)
    leprechaun.py (here)   — controller (npc op + interface buttons →
                              calls the engine, moves inventory)

Steps implemented
-----------------
STEP 3  OPNPC3 "Exchange" opens the interface pair (main modal 125 +
        side panel 126).
STEP 4  Store / Remove for the COUNTED kinds (the 10 in PACK: rake,
        dibber, spade, secateurs, trowel, buckets, compost, supercompost,
        ultracompost, plant cure). Main-panel slots (125:8-19) REMOVE
        from storage into the backpack; side-panel slots (126:1-12)
        STORE from the backpack into storage.
STEP 5  Quantity buttons 125:4-7 → set the selected-quantity varbit
        (7792), so step 4's decode uses the amount the player picked
        (1 / 5 / All / X). The client updates its own copy and highlight
        on click; the server records the same mode to stay in sync.

STEP 6  Deposit-all. The 125:20 "Deposit inventory" button (op1 baked
        into the .if3) and NPC op4 "Deposit-all" (fires with the
        interface closed) both deposit every carried farming tool,
        capped per kind, reusing the step-4/-7 workers. The NPC path has
        no auto varp flush, so _deposit_all flushes explicitly (a no-op
        second flush on the button path).
STEP 7  The three cap-1 special slots.
          - Watering can (125:12 / 126:5): stores a charge index into
            enum_136, highest-charge can first (mirrors getcarried).
          - Bottomless compost bucket (125:15 / 126:8): preserves the
            bucket's contents. The tier + uses live in the fill system
            (bottomless_bucket.py, session.obj_charges); storing transfers
            them into the storage varbits (type encodes empty=1 /
            filled-by-tier=tier+1, quantity holds uses) and clears the
            carried state, and withdrawing restores it.
          - Fairy / enchanted secateurs: share the step-4 secateurs
            component (no new registration — the bus raises on a
            duplicate key). Store / Remove / Banknote are fairy-aware via
            _slot_obj and _secateurs_store_obj, and storing one type
            while the other is stored is refused, never mixed.
STEP 8  Banknotes (main-slot op9). Withdraws a stored tool as its noted
        form, in the selected quantity, present only when the tool has a
        noted form (oc_cert(obj) != obj). Base->note is resolved once
        from server.obj_types (a note carries certtemplate>0 +
        certlink=<base>).

Still blocked
-------------
    - Produce-noting (using a farming produce item on the leprechaun to
      note it). OPNPCU (opcode 23) is defined but interaction_dispatcher
      never decodes it, so nothing publishes "npc_u"/"npc_u_specific" and
      a handler here would never fire. Needs an engine change first:
      decode OPNPCU and publish the event, then port the produce-noting
      logic and bind it by STORAGE_NPCS ids.

Auto-discovery / dispatch / handler kwargs / rendering-on-open are all
as documented in the step-3 header that this file replaces; the same
facts still hold. The one addition step 4 relies on:

Varp flush is automatic on BOTH click paths.
    - Direct op (op1-4): player_input_process._handle_if_button publishes
      the if_button event and then calls _flush_varps(session).
    - Remove-X / Store-X: the count dialog reply lands on
      RESUME_P_COUNTDIALOG; _handle_resume_countdialog invokes the
      callback with abs(count) and then calls _flush_varps(session).
So stored_set() (which only marks the parent varp dirty) is flushed for
us on either path — the workers below never flush varps themselves. They
DO call inv_send(), because inventory is not auto-sent.
"""

import logging

from engine.plugin.scripts.plugin_script import PluginScript
from api.script.script_dsl import on_op_npc, on_if_button_id
from api.player_output.ui_api import (if_open_main_side_pair, count_dialog,
                                      mes, if_set_events)
from api.player_output.interfaces import IfEvent
from api.player_output.output import _flush_varps
from engine.game.inv import (get_inv, inv_add, inv_remove, inv_count,
                             inv_send, INV_INVENTORY)
from content.skills.farming.leprechaun_defs import (
    STORAGE_NPCS, OP_EXCHANGE, OP_DEPOSIT_ALL, IFACE_MAIN, IFACE_SIDE,
    COUNTED_KINDS, CAP, MAIN_CHILD, SIDE_CHILD, DISPLAY_OBJ,
    QUANTITY_BUTTON, CMP_DEPOSIT_ALL,
    OBJ_SECATEURS, OBJ_FAIRY_SECATEURS,
    WATERING_CAN_LADDER,
    OBJ_BOTTOMLESS_EMPTY, OBJ_BOTTOMLESS_FILLED,
)
from content.skills.farming.leprechaun_storage import (
    stored_get, stored_set,
    selected_quantity_mode, set_selected_quantity_mode,
    wateringcan_get, wateringcan_store, wateringcan_clear,
    bottomless_get, bottomless_set, bottomless_clear,
    secateurs_is_fairy, secateurs_display_obj, secateurs_set_fairy,
)

logger = logging.getLogger("rsprox.leprechaun")

# Shown when a Store would mix the two secateurs types in the shared slot.
_MSG_SECATEURS_MIX = ("The tool leprechaun won't store both types of "
                      "secateurs at the same time.")


# ── Op → quantity decode (handoff §5.1, lines 167-170) ──────────────
# The client reorders slot ops so op1 is ALWAYS the currently-selected
# quantity, so the op index alone is NOT the amount — it has to be read
# together with farming_tools_selectedquantity (varbit 7792, 0..3).
# Same table for Remove (main) and Store (side). Value ∈ {int, "ALL", "X"}.
DECODE_QTY = {
    0: {1: 1,     2: 5,   3: "X", 4: "ALL"},   # selected = 1
    1: {1: 5,     2: 1,   3: "X", 4: "ALL"},   # selected = 5
    2: {1: "ALL", 2: 1,   3: 5,   4: "X"},      # selected = All
    3: {1: "X",   2: 1,   3: 5,   4: "ALL"},   # selected = X
}


class LeprechaunToolStoragePlugin(PluginScript):
    """Tool Leprechaun storage: open (step 3) + store/remove (step 4)."""

    def startup(self, context, server):
        bus = context.event_bus
        self.server = server

        # STEP 3 — Exchange opens the pair, on every leprechaun variant.
        for npc_id in STORAGE_NPCS:
            on_op_npc(bus, OP_EXCHANGE, npc_id, self._on_exchange)

        # STEP 4 — one Remove handler per main slot, one Store handler
        # per side slot, for the counted kinds only. _handle_if_button
        # passes only (session, op, sub) — the component that fired is
        # implicit in the registration key — so the kind is bound here
        # via a per-slot default arg (_k=kind).
        for kind in COUNTED_KINDS:
            on_if_button_id(
                bus, IFACE_MAIN, MAIN_CHILD[kind],
                lambda session, op, sub, _k=kind:
                    self._on_remove_slot(session, op, _k))
            on_if_button_id(
                bus, IFACE_SIDE, SIDE_CHILD[kind],
                lambda session, op, sub, _k=kind:
                    self._on_store_slot(session, op, _k))

        # STEP 5 — quantity buttons 125:4-7. The client already sets its
        # own copy of the varbit and re-highlights on click (clientscript
        # script2005 → set_selected_quantity + script1648, plus the
        # buttons' own canoeing_menu vartransmit). The op1 is also sent to
        # the server; we record the same mode so step 4's decode agrees
        # with what the player selected. No re-render nudge is needed —
        # _handle_if_button's auto-flush pushes the varbit, and the slot
        # ops are resolved server-side from it, not from a fresh transmit.
        for (iface, child), mode in QUANTITY_BUTTON.items():
            on_if_button_id(
                bus, iface, child,
                lambda session, op, sub, _m=mode:
                    set_selected_quantity_mode(session, _m))

        # STEP 6 — deposit-all: the 125:20 button (op1 baked into the
        # .if3) and NPC op4 Deposit-all. Both funnel into _deposit_all.
        # The button is an if_button (auto varp flush); the NPC op has no
        # auto flush, so _deposit_all flushes itself.
        on_if_button_id(bus, IFACE_MAIN, CMP_DEPOSIT_ALL[1],
                        self._on_deposit_all_button)
        for npc_id in STORAGE_NPCS:
            on_op_npc(bus, OP_DEPOSIT_ALL, npc_id, self._on_deposit_all_npc)

        # STEP 7 — the two cap-1 special slots that aren't counted kinds,
        # so the step-4 loop skipped them. One handler per component
        # (main = Remove, side = Store); op1 only. The fairy/enchanted
        # secateurs slot gets NO registration here — it rides the
        # secateurs component already wired in step 4 (subscribe() raises
        # on a duplicate key), and its store/remove/banknote paths are
        # fairy-aware via _slot_obj / _secateurs_store_obj below.
        on_if_button_id(bus, IFACE_MAIN, MAIN_CHILD["wateringcan"],
                        lambda session, op, sub:
                            self._on_wateringcan_slot(session, op, False))
        on_if_button_id(bus, IFACE_SIDE, SIDE_CHILD["wateringcan"],
                        lambda session, op, sub:
                            self._on_wateringcan_slot(session, op, True))
        on_if_button_id(bus, IFACE_MAIN, MAIN_CHILD["bottomless"],
                        lambda session, op, sub:
                            self._on_bottomless_slot(session, op, False))
        on_if_button_id(bus, IFACE_SIDE, SIDE_CHILD["bottomless"],
                        lambda session, op, sub:
                            self._on_bottomless_slot(session, op, True))

        logger.info(
            f"leprechaun tool storage: Exchange (op{OP_EXCHANGE}) on npc "
            f"{STORAGE_NPCS} → open {IFACE_MAIN}/{IFACE_SIDE}; "
            f"store/remove on {len(COUNTED_KINDS)} counted slots; "
            f"{len(QUANTITY_BUTTON)} quantity buttons; deposit-all "
            f"(button {CMP_DEPOSIT_ALL[0]}:{CMP_DEPOSIT_ALL[1]} + npc "
            f"op{OP_DEPOSIT_ALL}); watering-can + bottomless slots; "
            f"secateurs fairy-aware; op9 Banknotes"
        )

    # ── STEP 3: OPNPC3 Exchange — open the pair ─────────────────────
    def _on_exchange(self, session, npc, info, **_):

        if_open_main_side_pair(session, IFACE_MAIN, IFACE_SIDE,
                               colour=-1, transparency=-1)
        for (iface, child) in QUANTITY_BUTTON:
            if_set_events(session, (iface, child), -1, -1, IfEvent.Op1)
        logger.info(
            f"[{session.username}] Tool Leprechaun storage opened "
            f"(npc {getattr(npc, 'type_id', '?')})"
        )

    # ── STEP 4: slot ops ────────────────────────────────────────────
    def _spec_for(self, session, op):
        """Resolve (op, selected-quantity mode) → 1 | 5 | 'ALL' | 'X',
        or None for a non-quantity op (e.g. op10 Examine)."""
        mode = selected_quantity_mode(session)
        return DECODE_QTY.get(mode, DECODE_QTY[0]).get(op)

    def _on_remove_slot(self, session, op, kind):
        """Main panel 125:8-19. op1-4 = quantity Remove (via DECODE_QTY);
        op9 = Banknotes (withdraw as the noted form); op10 Examine and any
        other op = no-op. The obj withdrawn is fairy-aware for secateurs
        (see _slot_obj)."""
        stored = stored_get(session, kind)
        if op == 9:                           # Banknotes
            self._on_banknote_slot(session, kind, stored)
            return
        spec = self._spec_for(session, op)
        if spec is None:                      # Examine / unknown op
            return
        if stored <= 0:                       # empty slot
            return
        if spec == "X":
            count_dialog(session, "Remove how many?",
                         lambda n, _k=kind: self._do_remove(session, _k, n))
            return
        qty = stored if spec == "ALL" else spec
        self._do_remove(session, kind, qty)

    def _on_store_slot(self, session, op, kind):
        """Side panel 126:1-12 — store `kind` from the backpack. Secateurs
        resolves fairy-vs-normal from the backpack and refuses a mix (see
        _secateurs_store_obj); every other kind stores its fixed obj."""
        spec = self._spec_for(session, op)
        if spec is None:
            return
        inv = get_inv(session, INV_INVENTORY)
        if kind == "secateurs":
            obj, refuse = self._secateurs_store_obj(session, inv)
            if refuse:
                mes(session, refuse)
                return
            if obj is None:                   # nothing to store
                return
        else:
            obj = DISPLAY_OBJ[kind]
        carried = self._carried_total(inv, obj)
        if spec == "X":
            count_dialog(session, "Store how many?",
                         lambda n, _k=kind, _o=obj:
                             self._do_store(session, _k, n, obj=_o))
            return
        if carried <= 0:
            return
        qty = carried if spec == "ALL" else spec
        self._do_store(session, kind, qty, obj=obj)

    # ── workers (used by both the direct op and the X-dialog paths) ──
    def _slot_obj(self, session, kind):
        """Backing obj id for a slot. Secateurs is fairy-or-normal per the
        stored-type flag; every other kind is fixed (DISPLAY_OBJ)."""
        if kind == "secateurs":
            return secateurs_display_obj(session)
        return DISPLAY_OBJ[kind]

    # ── noted-aware carry helpers ───────────────────────────────────
    def _carried_total(self, inv, obj):
        """Un-noted + noted count for a store slot (mirrors proc 716)."""
        n = inv_count(inv, obj)
        note = self._noted_form(obj)
        if note is not None:
            n += inv_count(inv, note)
        return n

    def _remove_carried(self, inv, obj, qty):
        """Pull up to `qty`, spanning the un-noted then the noted form.
        Un-noted is consumed first so any leftover stays compact (noted).
        The client reports only a total, so the server-side split order is
        unobservable — FLAG for live-capture truing. Returns count removed."""
        removed = inv_remove(inv, obj, qty)
        if removed < qty:
            note = self._noted_form(obj)
            if note is not None:
                removed += inv_remove(inv, note, qty - removed)
        return removed

    def _do_remove(self, session, kind, qty, obj=None):
        """Move up to `qty` of `kind` storage -> backpack, capped by the
        stored count and free inventory space. `obj` defaults to the
        slot's backing obj (fairy-aware for secateurs). When the secateurs
        slot empties, the stored-type flag resets to normal."""
        stored = stored_get(session, kind)
        qty = min(int(qty), stored)
        if qty <= 0:
            return
        if obj is None:
            obj = self._slot_obj(session, kind)
        inv = get_inv(session, INV_INVENTORY)
        placed = inv_add(inv, self.server, obj, qty)   # <= free slots
        if placed <= 0:                                # backpack full
            return
        stored_set(session, kind, stored - placed)     # dirties varp
        if kind == "secateurs" and (stored - placed) <= 0:
            secateurs_set_fairy(session, False)         # reset to normal
        inv_send(session, inv)                          # varp flush is auto

    def _do_store(self, session, kind, qty, obj=None):
        """Move up to `qty` of `kind` backpack -> storage, capped by the
        carried count and the room under the kind's cap. `obj` is passed
        explicitly by the secateurs / deposit-all paths; otherwise it is
        the slot's backing obj. On a secateurs store the stored-type flag
        is set to match the obj actually moved (so it is written exactly
        when a secateurs is stored, never on a cancelled X-dialog)."""
        stored = stored_get(session, kind)
        room = CAP[kind] - stored
        if room <= 0:                                   # kind at cap
            return
        if obj is None:
            obj = self._slot_obj(session, kind)
        inv = get_inv(session, INV_INVENTORY)
        qty = min(int(qty), self._carried_total(inv, obj), room)
        if qty <= 0:
            return
        removed = self._remove_carried(inv, obj, qty)   # un-noted + noted
        if removed <= 0:
            return
        stored_set(session, kind, stored + removed)     # dirties varp
        if kind == "secateurs":
            secateurs_set_fairy(session, obj == OBJ_FAIRY_SECATEURS)
        inv_send(session, inv)                          # varp flush is auto

    # ── STEP 8: Banknotes (main-slot op9) ───────────────────────────
    def _noted_form(self, obj):
        """base obj id -> its noted (cert) obj id, or None if it has none.
        The base->note direction of CS2 oc_cert(): a note carries
        certtemplate>0 and certlink=<base>, so the reverse map is
        {certlink: note_id}. Built once from server.obj_types."""
        m = getattr(self, "_note_of", None)
        if m is None:
            m = {}
            for oid, t in getattr(self.server, "obj_types", {}).items():
                if getattr(t, "certtemplate", -1) > 0 and \
                        getattr(t, "certlink", -1) > 0:
                    m[t.certlink] = oid
            self._note_of = m
        return m.get(obj)

    def _on_banknote_slot(self, session, kind, stored):
        """op9 Banknotes: withdraw the stored tool as its noted form, in
        the currently-selected quantity. main_update only shows this op
        when oc_cert(displayobj) != displayobj, so `note is None` is the
        defensive no-op. op9 carries no per-amount variants, so the amount
        is the raw selected-quantity mode: 1 / 5 / All / X."""
        if stored <= 0:
            return
        obj = self._slot_obj(session, kind)
        note = self._noted_form(obj)
        if note is None:                                # no noted form
            return
        mode = selected_quantity_mode(session)          # 0=1 1=5 2=All 3=X
        if mode == 3:                                   # X
            count_dialog(session, "Bank how many?",
                         lambda n, _k=kind, _n=note:
                             self._do_remove_noted(session, _k, n, _n))
            return
        amount = stored if mode == 2 else (5 if mode == 1 else 1)
        self._do_remove_noted(session, kind, amount, note)

    def _do_remove_noted(self, session, kind, qty, note_obj):
        """Withdraw `qty` of `kind` from storage as `note_obj` (the noted
        form). Noted objs stack, so inv_add places the whole amount when
        any stack or free slot exists -> placed is qty or 0."""
        stored = stored_get(session, kind)
        qty = min(int(qty), stored)
        if qty <= 0:
            return
        inv = get_inv(session, INV_INVENTORY)
        placed = inv_add(inv, self.server, note_obj, qty)
        if placed <= 0:                                 # no room
            return
        stored_set(session, kind, stored - placed)
        if kind == "secateurs" and (stored - placed) <= 0:
            secateurs_set_fairy(session, False)
        inv_send(session, inv)

    # ── STEP 7: fairy/enchanted secateurs decision (no mixing) ──────
    def _secateurs_store_obj(self, session, inv):
        """Decide which secateurs obj a Store should move, enforcing the
        no-mix rule. Returns (obj_or_None, refuse_msg_or_None):
          - a type already stored -> only that type may be added; the
            other type in the backpack is refused (message).
          - empty slot            -> fairy takes priority over normal
            (mirrors farming_tools_getcarried).
          - nothing carried       -> (None, None), a silent no-op.
        The stored-type flag is written by _do_store when the move happens,
        so a cancelled X-dialog leaves no stale flag."""
        n_fairy = self._carried_total(inv, OBJ_FAIRY_SECATEURS)
        n_norm = self._carried_total(inv, OBJ_SECATEURS)
        stored = stored_get(session, "secateurs")
        if stored > 0:
            if secateurs_is_fairy(session):
                if n_fairy > 0:
                    return OBJ_FAIRY_SECATEURS, None
                if n_norm > 0:
                    return None, _MSG_SECATEURS_MIX
                return None, None
            if n_norm > 0:
                return OBJ_SECATEURS, None
            if n_fairy > 0:
                return None, _MSG_SECATEURS_MIX
            return None, None
        if n_fairy > 0:
            return OBJ_FAIRY_SECATEURS, None
        if n_norm > 0:
            return OBJ_SECATEURS, None
        return None, None

    # ── STEP 6: deposit-all ─────────────────────────────────────────
    def _on_deposit_all_button(self, session, op, sub):
        """125:20 op1 'Deposit inventory' (op baked into the .if3)."""
        self._deposit_all(session)

    def _on_deposit_all_npc(self, session, npc, info, **_):
        """NPC op4 Deposit-all — fires on arrival, interface closed."""
        self._deposit_all(session)

    def _deposit_all(self, session):
        """Deposit every carried farming tool, each capped per kind, plus
        the two special slots. Reuses the step-4/-7 workers. Per-kind
        refusals (mixed secateurs) are silent here — deposit-all does not
        spam messages. Flushes varps at the end: the NPC-op path has no
        auto flush; on the 125:20 button path this is a harmless second
        flush (flush_changed already cleared)."""
        inv = get_inv(session, INV_INVENTORY)   # same object the workers see
        for kind in COUNTED_KINDS:
            if kind == "secateurs":
                obj, _refuse = self._secateurs_store_obj(session, inv)
                if obj is None:
                    continue
            else:
                obj = DISPLAY_OBJ[kind]
            carried = self._carried_total(inv, obj)
            if carried > 0:
                self._do_store(session, kind, carried, obj=obj)
        self._deposit_wateringcan(session, inv)
        self._deposit_bottomless(session, inv)
        _flush_varps(session)

    def _deposit_wateringcan(self, session, inv):
        """Deposit a carried watering can into the single can slot,
        highest-charge can first (mirrors getcarried). Silent no-op if a
        can is already stored or none is carried."""
        if wateringcan_get(session)[1] != 0:            # already have one
            return
        for key in sorted(WATERING_CAN_LADDER, reverse=True):
            obj = WATERING_CAN_LADDER[key]
            if self._carried_total(inv, obj) > 0:       # loose or noted
                if self._remove_carried(inv, obj, 1) > 0:
                    wateringcan_store(session, obj)     # store the un-noted can
                    inv_send(session, inv)
                return

    def _deposit_bottomless(self, session, inv):
        """Deposit a carried bottomless compost bucket, preserving its
        contents. The tier + uses live in the fill system (bottomless_-
        bucket.py, via server.bottomless_bucket); moving the bucket into
        the leprechaun transfers that state into the storage varbits and
        clears the carried state. Filled is deposited before empty. Silent
        no-op if one is already stored or none is carried."""
        if bottomless_get(session)[1] != 0:             # type != 0
            return
        if inv_count(inv, OBJ_BOTTOMLESS_FILLED) > 0:
            item = OBJ_BOTTOMLESS_FILLED
        elif inv_count(inv, OBJ_BOTTOMLESS_EMPTY) > 0:
            item = OBJ_BOTTOMLESS_EMPTY
        else:
            return
        if inv_remove(inv, item, 1) <= 0:
            return
        type_val, charge = self._bottomless_pack_out(session, item)
        bottomless_set(session, type_val, charge)
        inv_send(session, inv)

    def _bottomless_pack_out(self, session, item):
        """Item leaving the pack -> (type_val, charge) for the storage
        varbits, pulling tier+uses out of the fill system and clearing it.
        Empty -> (1, 0). Filled -> (tier + 1, uses). If the fill plugin is
        absent, or a filled bucket reports no charge, it still stores as
        filled (type 2, charge 0) so its appearance round-trips."""
        bl = getattr(self.server, "bottomless_bucket", None)
        if item == OBJ_BOTTOMLESS_EMPTY:
            if bl is not None:
                bl.leprechaun_unload(session)           # clear any stale
            return 1, 0
        if bl is None:
            return 2, 0                                 # filled, unknown
        tier, uses = bl.leprechaun_unload(session)
        if tier and uses > 0:
            return tier + 1, uses
        return 2, 0                                     # filled, no charge

    # ── STEP 7: special-slot handlers (watering can, bottomless) ────
    def _on_wateringcan_slot(self, session, op, store):
        """125:12 (Remove) / 126:5 (Store). op1 only; op10 Examine and any
        other op are no-ops. Store reuses the deposit worker."""
        if op != 1:
            return
        inv = get_inv(session, INV_INVENTORY)
        if store:
            self._deposit_wateringcan(session, inv)
            return
        obj, key = wateringcan_get(session)
        if key == 0 or obj is None:                     # nothing stored
            return
        if inv_add(inv, self.server, obj, 1) <= 0:      # backpack full
            return
        wateringcan_clear(session)
        inv_send(session, inv)

    def _on_bottomless_slot(self, session, op, store):
        """125:15 (Remove) / 126:8 (Store). op1 only."""
        if op != 1:
            return
        inv = get_inv(session, INV_INVENTORY)
        if store:
            self._deposit_bottomless(session, inv)
            return
        obj, type_val, charge = bottomless_get(session)
        if type_val == 0 or obj is None:                # nothing stored
            return
        if inv_add(inv, self.server, obj, 1) <= 0:      # backpack full
            return
        self._bottomless_pack_in(session, type_val, charge)
        bottomless_clear(session)
        inv_send(session, inv)

    def _bottomless_pack_in(self, session, type_val, charge):
        """Withdraw -> restore the fill system from the storage varbits.
        type 1 -> empty (no charge); type > 1 -> tier = type - 1, uses =
        charge. No-op if the fill plugin is absent."""
        bl = getattr(self.server, "bottomless_bucket", None)
        if bl is None:
            return
        if type_val > 1:
            bl.leprechaun_load(session, type_val - 1, charge)
        else:
            bl.leprechaun_load(session, None, 0)        # ensure cleared