from api.player_output.dialogs import mesbox, npc_dialogue
from api.player_output.ui_api import mes
from engine.events.event_bus import PluginScript
from engine.game.loc_world import _send_synth_sound
from engine.game.movement import action_position
from engine.game.player_queue import cancel_action, queue_action

from .door_data import DOOR_DATA


_DOOR_REPLY = "locked_door_reply"


class LockedDoors(PluginScript):
    def startup(self, bus, server):
        self.by_id = {loc_id: entry for entry in DOOR_DATA["locked"] for loc_id in entry["ids"]}
        self.npcs = {npc.sym_name: npc for npc in server.entity_defs.npcs.values()}
        bus.subscribe_unbound("door:toggle", self.refuse)

    def refuse(self, request):
        entry = self.by_id.get(request["loc"].id)
        if request["handled"] or entry is None:
            return
        request["handled"] = True
        session = request["session"]
        origin = action_position(session)

        def answer(player):
            if action_position(player) != origin:
                return
            if entry.get("sound"):
                _send_synth_sound(player, entry["sound"])
            if (npc := self.npcs.get(entry.get("npc"))) is not None:
                npc_dialogue(player, npc.id, npc.name, entry["message"], expression=entry["expression"])
            elif entry.get("box"):
                mesbox(player, entry["message"], None)
            else:
                mes(player, entry["message"])

        if entry.get("delay"):
            queue_action(session, entry["delay"], answer, key=_DOOR_REPLY)
        else:
            cancel_action(session, _DOOR_REPLY)
            answer(session)
