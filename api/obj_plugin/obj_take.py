from api.player_output.output import _msg, _synth_sound
from api.script.script_dsl import on_op_obj_generic
from engine.events.event_bus import PluginScript
from engine.game.inv import Inv, _get_inv, inv_add, inv_send

SYNTH_PICK2 = 2582
MAX_STACK_SIZE = 0x7FFFFFFF
MSG_TAKEN = "Too late - it's gone!"
MSG_INVSPACE = "You don't have enough inventory space to hold that item."


def prepare_take(server, session, obj):
    if obj is None or not server.ground_objs.is_visible(obj, session.cur_level, session.username):
        _msg(session, MSG_TAKEN)
        return None

    inv = _get_inv(session)
    planned = Inv(inv.inv_id, inv.size, stack=inv.stack, scope="temp")
    planned[:] = inv
    planned.clear_modified()
    placed = inv_add(planned, server, obj.obj_id, obj.count, meta=obj.meta)
    overflow = any(planned[slot][1] > MAX_STACK_SIZE for slot in planned.modified)
    if placed <= 0 or placed != obj.count or overflow:
        _msg(session, MSG_INVSPACE)
        return None
    return planned


def take_ground_obj(server, session, obj, *, play_sound=True):
    planned = prepare_take(server, session, obj)
    if planned is None:
        return False
    registry = server.ground_objs
    if not registry.delete(obj):
        _msg(session, MSG_TAKEN)
        return False

    inv = _get_inv(session)
    for slot in planned.modified:
        inv[slot] = planned[slot]
    registry.send_obj_del(session, obj.obj_id, obj.count, *obj.coord_key)
    inv_send(session, inv)
    if play_sound:
        _synth_sound(session, SYNTH_PICK2)
    return True


class ObjTakePlugin(PluginScript):
    def startup(self, bus, server):
        self.server = server
        for op in range(1, 6):
            on_op_obj_generic(bus, op, "take", self._on_take)

    def _on_take(self, session, info, **_):
        take_ground_obj(self.server, session, info.get("ground_obj"))
