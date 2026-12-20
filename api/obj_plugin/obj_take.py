from api.player_output.output import _msg, _synth_sound
from api.script.script_dsl import on_op_obj_generic
from engine.events.event_bus import PluginScript
from engine.game.inv import _get_inv, inv_plan_exchange, inv_send
from engine.game.item import item_stack

SYNTH_PICK2 = 2582
MSG_TAKEN = "Too late - it's gone!"
MSG_INVSPACE = "You don't have enough inventory space to hold that item."


def prepare_take(server, session, obj):
    if obj is None or not server.ground_objs.is_visible(obj, session.cur_level, session.username):
        _msg(session, MSG_TAKEN)
        return None

    item = item_stack(obj.obj_id, obj.count, obj.meta)
    planned = inv_plan_exchange(_get_inv(session), server, (), [item])
    if planned is None:
        _msg(session, MSG_INVSPACE)
        return None
    return planned


def take_ground_obj(server, session, obj, *, play_sound=True, repeatable=False):
    """Transfer the visible stack, leaving a repeatable supply in the world."""
    planned = prepare_take(server, session, obj)
    if planned is None:
        return False
    registry = server.ground_objs
    if not repeatable and not registry.delete(obj):
        _msg(session, MSG_TAKEN)
        return False

    inv = _get_inv(session)
    inv.apply(planned)
    if not repeatable:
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
