"""Refuse the locked door operations catalogued by TSPS LockedDoors.plugin.js."""

from api.player_output.dialogs import mesbox, npc_dialogue
from engine.plugin.scripts.plugin_script import PluginScript
from engine.game.loc_world import _send_synth_sound
from engine.game.player_queue import queue_action

from .door_data import DOOR_DATA


class LockedDoors(PluginScript):
    def startup(self, context, server):
        bus = context.event_bus
        self.by_id = {loc_id: entry for entry in DOOR_DATA["locked"] for loc_id in entry["ids"]}
        self.npcs = {npc.sym_name: npc for npc in server.entity_defs.npcs.values()}
        bus.subscribe_unbound("door:toggle", self.refuse)

    def refuse(self, request):
        entry = self.by_id.get(request["loc"].id)
        if request["handled"] or entry is None:
            return
        request["handled"] = True
        session = request["session"]
        origin = (session.cur_x, session.cur_z, session.cur_level)
        token = object()
        session.pending_locked_door = token

        def answer(player):
            if getattr(player, "pending_locked_door", None) is not token:
                return
            player.pending_locked_door = None
            if (player.cur_x, player.cur_z, player.cur_level) != origin:
                return
            if entry.get("sound"):
                _send_synth_sound(player, entry["sound"])
            if (npc := self.npcs.get(entry.get("npc"))) is not None:
                npc_dialogue(player, npc.id, npc.name, entry["message"], expression=entry["expression"])
            elif entry.get("box"):
                mesbox(player, entry["message"], None)
            else:
                request["dispatcher"].send_message(player, entry["message"])

        if entry.get("delay"):
            queue_action(session, entry["delay"], answer)
        else:
            answer(session)
