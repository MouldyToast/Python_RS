from api.instances.instance_manager import InstanceManager
from engine.game.map_clock import MapClock
from engine.plugin.scripts.plugin_script import PluginScript
from api.script.script_dsl import on_player_logout


class InstanceLifecycleScript(PluginScript):
    def __init__(self, manager: InstanceManager, world_clock: MapClock):
        self.manager = manager
        self.world_clock = world_clock

    def startup(self, context):
        on_player_logout(context.event_bus, self.on_logout)
        context.event_bus.subscribe_unbound("npc_death", self.on_npc_death)

    def on_logout(self, session, **_):
        if getattr(session, "fully_ready", False):
            self.manager.handle_logout(session, self.world_clock.cycle)

    def on_npc_death(self, npc, killer_session=None, **_):
        # The engine queues respawn after kill contributions. Wave NPCs
        # must stay dead, even when the killer disconnected.
        manager = self.manager
        room = manager.session_for_id(manager.instance_for_npc(npc))
        if room is None:
            return
        if not room.spec.respawn_npcs:
            manager.npc_despawner(npc)
        if killer_session is None:
            manager.handle_boss_kill(npc, self.world_clock.cycle)
