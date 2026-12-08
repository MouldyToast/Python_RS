"""
obj_take.py — default "Take" handler for ground items.

[OR: api/obj-plugin/ObjTakePlugin.kt]

Lives at: content/obj_take.py  (top-level content/, scanned by
load_plugins at startup like combat_plugin / music_plugin).

Default-handler mechanism: rsmod uses onDefaultOpObj3.  Our
interaction_dispatcher already checks a specific `obj_op{n}` handler
by obj id FIRST, then falls through to `obj_op{n}_text` keyed on
hash(op_text) — so registering the generic text handler for "take"
IS the default: any item with a specific handler wins, everything
else lands here.  No event_bus change needed.

Ops 1–5 are all registered because a handful of objs carry Take on a
non-standard slot; the standard ground-op layout has Take on op3.

Messages + pickup sound match rsmod (Constants.dm_take_*, synths.pick2
= synth 2582 per rsmod .data/symbols/synth.sym — NOT 2739).
"""

import logging

from engine.events.event_bus import PluginScript
from api.script.script_dsl import on_op_obj_generic
from api.player_output.output import _msg, _synth_sound
from engine.game.inv import _get_inv, inv_add, inv_has_space, inv_send

logger = logging.getLogger("rsprox.obj_take")

SYNTH_PICK2 = 2582            # rsmod synths.pick2

MSG_TAKEN = "Too late - it's gone!"
MSG_INVSPACE = "You don't have enough inventory space to hold that item."


class ObjTakePlugin(PluginScript):
    def startup(self, bus, server):
        self.server = server
        for op in range(1, 6):
            on_op_obj_generic(bus, op, "take", self._on_take)
        logger.info("obj_take: default Take handler registered (op1-5)")

    def _on_take(self, session, info, **_):
        x, z = info["x"], info["z"]
        level = session.cur_level
        reg = self.server.ground_objs
        gobj = info.get("ground_obj")
        if gobj is None or not reg.is_visible(gobj, level, session.username):
            _msg(session, MSG_TAKEN)
            return

        # 2. Inventory space (stack-aware).
        inv = _get_inv(session)
        can_fit = (inv.has_free_space() if gobj.meta else
                   inv_has_space(inv, self.server, gobj.obj_id, gobj.count))
        if not can_fit:
            _msg(session, MSG_INVSPACE)
            return

        # 3. Remove from ground (registry + OBJ_DEL on the wire).
        #    remove_and_send returning False = another actor got it
        #    between click and handler fire — same race as rsmod's
        #    repo.del(obj) failure branch.
        if not reg.remove_and_send(session, gobj):
            _msg(session, MSG_TAKEN)
            return

        # 4. Add to inventory + resync.
        placed = inv_add(inv, self.server, gobj.obj_id, gobj.count, meta=gobj.meta)
        inv_send(session, inv)
        logger.info(f"[{session.username}] take obj {gobj.obj_id} "
                    f"x{placed} @ ({x},{z},{level})")

        # 5. Pickup sound (rsmod synths.pick2).
        _synth_sound(session, SYNTH_PICK2)
