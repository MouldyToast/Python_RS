"""Prepare NPC updates and resolve world entity durations before player output."""

from engine.world import current_world
from engine.process.player_build_area_processor import root_position


class WorldPostTickProcess:
    def __init__(self, npc_world, loc_world, world=None):
        self.world = world if world is not None else current_world()
        self.npc_world = npc_world
        self.loc_world = loc_world

    def process(self, active, tick):
        views = (
            (*root_position(session), session.npc_info_state.render_distance)
            for session in active
            if session.logged_in and session.npc_info_state is not None
        )
        npc_updates = self.npc_world.prepare_updates(views)
        self.npc_world.post_tick()

        self.loc_world.process_reverts(tick, active)
        manager = self.world.instance_manager
        if manager is not None:
            for area in tuple(manager.sessions.values()):
                if area.loc_world is not None and not area.destroyed:
                    area.loc_world.process_reverts(tick, area.players.values())
        ground_objs = self.world.ground_objs
        if ground_objs is not None:
            ground_objs.tick(tick)
        return npc_updates
