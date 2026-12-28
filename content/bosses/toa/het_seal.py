from functools import partial

from api.instances.room_npc import RoomNpc
from api.player_output.ui_api import mes
from api.script.script_dsl import on_op_npc


PROTECTED = 11706
SPAWN = (3679, 5279)


def register(bus, instance_for):
    on_op_npc(bus, 1, PROTECTED, partial(_destroy, instance_for))


def build(instance, npcs):
    room = instance.toa_raid.room
    seal = RoomNpc(instance, npcs, PROTECTED, SPAWN, current=lambda: instance.toa_raid.room is room)
    instance.toa_raid.game_state["het"] = {"seal": seal}
    seal.ensure()


def _destroy(instance_for, session, npc, **_):
    instance = instance_for(session)
    if instance is None or instance.toa_raid.current_room != "het":
        return
    state = instance.toa_raid.game_state.get("het")
    if state is not None and npc is not None and npc is state["seal"].npc:
        mes(session, "The seal is protected.")
