"""Inventory and equipment actions from TSPS ToxicBlowpipe.plugin.js."""

from dataclasses import replace

from api.combat.combat_weapon.combat_equipment import WEARPOS_RIGHTHAND
from api.combat.ranged.blowpipe import BlowpipeState, DARTS, LIMIT, PIPES, SCALES
from api.player_output.dialogs import choice_dialog
from api.player_output.output import _msg
from api.script.script_dsl import on_op_held, on_op_held_u, on_op_worn
from engine.events.event_bus import PluginScript
from engine.game.inv import _get_inv, inv_add, inv_send


class ToxicBlowpipePlugin(PluginScript):
    def startup(self, bus, server):
        self.server = server
        poisoned_darts = (
            812, 813, 814, 815, 816, 817, 3094, 5628, 5629, 5630, 5631,
            5632, 5633, 5634, 5635, 5636, 5637, 5638, 5639, 5640, 5641,
            11231, 11233, 11234, 25851, 25855, 25857,
        )
        for obj_id, pipe in PIPES.items():
            for material in DARTS:
                on_op_held_u(bus, obj_id, material, self._load)
            if pipe.uses_scales:
                on_op_held_u(bus, obj_id, SCALES, self._load)
            else:
                for material in poisoned_darts:
                    on_op_held_u(bus, obj_id, material, self._reject_dart)
            if obj_id == pipe.charged:
                on_op_held(bus, 3, obj_id, self._check_held)
                on_op_worn(bus, 2, obj_id, self._check_worn)
                on_op_held(bus, 4, obj_id, self._unload)
                if pipe.uses_scales:
                    on_op_held(bus, 5, obj_id, self._uncharge)

    @staticmethod
    def _reject_dart(session, **_):
        _msg(session, "You can't use that kind of dart.")

    def _load(self, session, first_slot, second_slot, **_):
        inv = _get_inv(session)
        pipe_item, material = inv[first_slot], inv[second_slot]
        material_id, quantity = material
        state = BlowpipeState.read(pipe_item)
        previous = None
        if material_id == SCALES:
            added = min(quantity, LIMIT - state.scales)
            if not added:
                _msg(session, "Your blowpipe cannot hold any more scales.")
                return
            state = replace(state, scales=state.scales + added)
        else:
            swapping = state.dart_count > 0 and state.dart_id != material_id
            added = min(quantity, LIMIT - (0 if swapping else state.dart_count))
            if not added:
                _msg(session, "Your blowpipe cannot hold any more darts.")
                return
            if swapping:
                merge = next((entry for entry in inv if entry and entry[0] == state.dart_id), None)
                if ((merge and merge[1] + state.dart_count > 0x7fffffff)
                        or (not merge and not inv.has_free_space() and added != quantity)):
                    _msg(session, "You need more inventory space to swap the loaded darts.")
                    return
            previous = (state.dart_id, state.dart_count) if swapping else None
            state = replace(state, dart_id=material_id, dart_count=(0 if swapping else state.dart_count) + added)
        inv[second_slot] = (material_id, quantity - added) if added != quantity else None
        if previous is not None:
            inv_add(inv, self.server, *previous)
        inv[first_slot] = state.write(pipe_item)
        inv_send(session, inv)
        self._show(session, state)

    def _show(self, session, state):
        parts = []
        if state.dart_count:
            dart = self.server.entity_defs.objs[state.dart_id].name
            parts.append(f"Darts: <col=007f00>{dart} x {state.dart_count:,}</col>.")
        elif state.scales:
            parts.append("Darts: <col=007f00>None</col>.")
        if state.scales:
            parts.append(f"Scales: <col=007f00>{state.scales:,} ({state.scales / LIMIT:.1%})</col>.")
        if parts:
            _msg(session, " ".join(parts))

    def _check_held(self, session, slot, **_):
        self._show(session, BlowpipeState.read(_get_inv(session)[slot]))

    def _check_worn(self, session, **_):
        self._show(session, BlowpipeState.read(session.worn[WEARPOS_RIGHTHAND]))

    def _unload(self, session, slot, **_):
        self._confirm_remove(session, slot, both=False)

    def _uncharge(self, session, slot, **_):
        self._confirm_remove(session, slot, both=True)

    def _confirm_remove(self, session, slot, *, both):
        inv = _get_inv(session)
        item = inv[slot]
        state = BlowpipeState.read(item)
        returns = []
        if state.dart_count:
            returns.append((state.dart_id, state.dart_count))
        if both and state.scales:
            returns.append((SCALES, state.scales))
        if not returns:
            return

        def confirm(choice):
            if choice != 1 or inv[slot] is not item:
                return
            missing = 0
            for obj_id, count in returns:
                stack = next((entry for entry in inv if entry and entry[0] == obj_id), None)
                if stack is None:
                    missing += 1
                elif stack[1] + count > 0x7fffffff:
                    _msg(session, "You don't have enough free inventory space to do that.")
                    return
            if inv.free_space() < missing:
                _msg(session, "You don't have enough free inventory space to do that.")
                return
            for obj_id, count in returns:
                inv_add(inv, self.server, obj_id, count)
            inv[slot] = BlowpipeState(scales=0 if both else state.scales).write(item)
            inv_send(session, inv)

        choice_dialog(session, "Are you sure you want to uncharge it?", ["Yes", "No"], confirm)
