import logging
from functools import partial

from engine.events.event_bus import PluginScript
from api.script.script_dsl import on_op_npc, on_modal_button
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

_MSG_SECATEURS_MIX = ("The tool leprechaun won't store both types of "
                      "secateurs at the same time.")


DECODE_QTY = {
    0: {1: 1,     2: 5,   3: "X", 4: "ALL"},
    1: {1: 5,     2: 1,   3: "X", 4: "ALL"},
    2: {1: "ALL", 2: 1,   3: 5,   4: "X"},
    3: {1: "X",   2: 1,   3: 5,   4: "ALL"},
}


class LeprechaunToolStoragePlugin(PluginScript):

    def startup(self, bus, server):
        self.server = server

        for npc_id in STORAGE_NPCS:
            on_op_npc(bus, OP_EXCHANGE, npc_id, self._on_exchange)
            on_op_npc(bus, OP_DEPOSIT_ALL, npc_id, self._on_deposit_all_npc)

        modal = (IFACE_MAIN, IFACE_SIDE)
        for kind in COUNTED_KINDS:
            on_modal_button(bus, (IFACE_MAIN, MAIN_CHILD[kind]), modal,
                            partial(self._on_remove_slot, kind=kind), ops=(1, 2, 3, 4, 9))
            on_modal_button(bus, (IFACE_SIDE, SIDE_CHILD[kind]), modal,
                            partial(self._on_store_slot, kind=kind), ops=(1, 2, 3, 4))

        for component, mode in QUANTITY_BUTTON.items():
            on_modal_button(bus, component, modal,
                            lambda session, op, mode=mode: set_selected_quantity_mode(session, mode))

        on_modal_button(bus, CMP_DEPOSIT_ALL, modal, lambda session, op: self._deposit_all(session))
        for kind, handler in (("wateringcan", self._on_wateringcan_slot),
                              ("bottomless", self._on_bottomless_slot)):
            on_modal_button(bus, (IFACE_MAIN, MAIN_CHILD[kind]), modal, partial(handler, store=False))
            on_modal_button(bus, (IFACE_SIDE, SIDE_CHILD[kind]), modal, partial(handler, store=True))

    def _on_exchange(self, session, npc, info, **_):
        if_open_main_side_pair(session, IFACE_MAIN, IFACE_SIDE,
                               colour=-1, transparency=-1)
        for (iface, child) in QUANTITY_BUTTON:
            if_set_events(session, (iface, child), -1, -1, IfEvent.Op1)
        logger.info(
            f"[{session.username}] Tool Leprechaun storage opened "
            f"(npc {getattr(npc, 'type_id', '?')})"
        )

    def _spec_for(self, session, op):
        mode = selected_quantity_mode(session)
        return DECODE_QTY.get(mode, DECODE_QTY[0]).get(op)

    def _on_remove_slot(self, session, op, kind):
        stored = stored_get(session, kind)
        if not stored:
            return False
        obj = self._slot_obj(session, kind)
        noted = op == 9
        output = self._noted_form(obj) if noted else obj
        if output is None:
            return False
        spec = self._spec_for(session, 1 if noted else op)

        def remove(amount):
            if self._slot_obj(session, kind) == obj:
                self._do_remove(session, kind, amount, output)

        if spec == "X":
            count_dialog(session, "Bank how many?" if noted else "Remove how many?", remove)
        elif spec:
            remove(stored if spec == "ALL" else spec)

    def _on_store_slot(self, session, op, kind):
        spec = self._spec_for(session, op)
        if spec is None:
            return
        inv = get_inv(session, INV_INVENTORY)
        if kind == "secateurs":
            obj, refuse = self._secateurs_store_obj(session, inv)
            if refuse:
                mes(session, refuse)
                return False
            if obj is None:
                return False
        else:
            obj = DISPLAY_OBJ[kind]
        carried = self._carried_total(inv, obj)
        if not carried or stored_get(session, kind) >= CAP[kind]:
            return False
        if spec == "X":
            count_dialog(session, "Store how many?", partial(self._do_store, session, kind, obj=obj))
        else:
            self._do_store(session, kind, carried if spec == "ALL" else spec, obj=obj)

    def _slot_obj(self, session, kind):
        if kind == "secateurs":
            return secateurs_display_obj(session)
        return DISPLAY_OBJ[kind]

    def _carried_total(self, inv, obj):
        n = inv_count(inv, obj)
        note = self._noted_form(obj)
        if note is not None:
            n += inv_count(inv, note)
        return n

    def _remove_carried(self, inv, obj, qty):
        removed = inv_remove(inv, obj, qty)
        if removed < qty:
            note = self._noted_form(obj)
            if note is not None:
                removed += inv_remove(inv, note, qty - removed)
        return removed

    def _do_remove(self, session, kind, qty, obj):
        stored = stored_get(session, kind)
        qty = min(int(qty), stored)
        if qty <= 0:
            return
        inv = get_inv(session, INV_INVENTORY)
        placed = inv_add(inv, self.server, obj, qty)
        if placed <= 0:
            return
        stored_set(session, kind, stored - placed)
        if kind == "secateurs" and (stored - placed) <= 0:
            secateurs_set_fairy(session, False)
        inv_send(session, inv)

    def _do_store(self, session, kind, qty, obj):
        stored = stored_get(session, kind)
        if kind == "secateurs" and stored and obj != self._slot_obj(session, kind):
            return
        room = CAP[kind] - stored
        if room <= 0:
            return
        inv = get_inv(session, INV_INVENTORY)
        qty = min(int(qty), self._carried_total(inv, obj), room)
        if qty <= 0:
            return
        removed = self._remove_carried(inv, obj, qty)
        if removed <= 0:
            return
        stored_set(session, kind, stored + removed)
        if kind == "secateurs":
            secateurs_set_fairy(session, obj == OBJ_FAIRY_SECATEURS)
        inv_send(session, inv)

    def _noted_form(self, obj):
        m = getattr(self, "_note_of", None)
        if m is None:
            m = {}
            for oid, t in getattr(self.server, "obj_types", {}).items():
                if getattr(t, "certtemplate", -1) > 0 and \
                        getattr(t, "certlink", -1) > 0:
                    m[t.certlink] = oid
            self._note_of = m
        return m.get(obj)

    def _secateurs_store_obj(self, session, inv):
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

    def _on_deposit_all_npc(self, session, npc, info, **_):
        self._deposit_all(session)

    def _deposit_all(self, session):
        inv = get_inv(session, INV_INVENTORY)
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
        if wateringcan_get(session)[1] != 0:
            return
        for key in sorted(WATERING_CAN_LADDER, reverse=True):
            obj = WATERING_CAN_LADDER[key]
            if self._carried_total(inv, obj) > 0:
                if self._remove_carried(inv, obj, 1) > 0:
                    wateringcan_store(session, obj)
                    inv_send(session, inv)
                return

    def _deposit_bottomless(self, session, inv):
        if bottomless_get(session)[1] != 0:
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
        bl = getattr(self.server, "bottomless_bucket", None)
        if item == OBJ_BOTTOMLESS_EMPTY:
            if bl is not None:
                bl.leprechaun_unload(session)
            return 1, 0
        if bl is None:
            return 2, 0
        tier, uses = bl.leprechaun_unload(session)
        if tier and uses > 0:
            return tier + 1, uses
        return 2, 0

    def _on_wateringcan_slot(self, session, op, store):
        if op != 1:
            return
        inv = get_inv(session, INV_INVENTORY)
        if store:
            self._deposit_wateringcan(session, inv)
            return
        obj, key = wateringcan_get(session)
        if key == 0 or obj is None:
            return
        if inv_add(inv, self.server, obj, 1) <= 0:
            return
        wateringcan_clear(session)
        inv_send(session, inv)

    def _on_bottomless_slot(self, session, op, store):
        if op != 1:
            return
        inv = get_inv(session, INV_INVENTORY)
        if store:
            self._deposit_bottomless(session, inv)
            return
        obj, type_val, charge = bottomless_get(session)
        if type_val == 0 or obj is None:
            return
        if inv_add(inv, self.server, obj, 1) <= 0:
            return
        self._bottomless_pack_in(session, type_val, charge)
        bottomless_clear(session)
        inv_send(session, inv)

    def _bottomless_pack_in(self, session, type_val, charge):
        bl = getattr(self.server, "bottomless_bucket", None)
        if bl is None:
            return
        if type_val > 1:
            bl.leprechaun_load(session, type_val - 1, charge)
        else:
            bl.leprechaun_load(session, None, 0)