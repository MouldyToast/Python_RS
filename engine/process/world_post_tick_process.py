"""Prepare NPC updates and resolve world entity durations before player output."""

from engine.game.ground_obj import get_ground_objs


class WorldPostTickProcess:
    def __init__(self, npc_world, loc_world):
        self.npc_world = npc_world
        self.loc_world = loc_world

    def process(self, active, tick):
        npc_updates = self.npc_world.prepare_updates()
        self.npc_world.post_tick()
        # Animation priority belongs to the same tick as the live NPC sequence.
        for session in active:
            combat = getattr(session, "combat", None)
            if combat is not None:
                combat.npc_anim_prio.clear()

        self.loc_world.process_reverts(tick, active)
        ground_objs = get_ground_objs()
        if ground_objs is not None:
            ground_objs.tick(tick)
        return npc_updates
