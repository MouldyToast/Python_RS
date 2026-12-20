from net.session_output import send as send_packet
import logging

from net.rebuild import rebuild_login, rebuild_normal, rebuild_region
from api.instances.instance_region import in_instance_area, get_region_manager

logger = logging.getLogger("rsprox.buildarea")


def root_position(session):
    """Use the boat anchor for the root scene while player coordinates are deck-local."""
    ride = getattr(session, "worldentity_ride", None)
    if ride is not None:
        return ride[1], ride[2], ride[3]
    return session.cur_x, session.cur_z, session.cur_level


class PlayerBuildAreaProcessor:
    def __init__(self, map_loader):
        self.map_loader = map_loader

    async def initialize(self, session, x, z, level, registry):
        packet = rebuild_login(player_index=session.player_index, coord_x=x,
                               coord_z=z, level=level, world_area=0, registry=registry)
        send_packet(session, *packet, "REBUILD_LOGIN")
        await session.writer.drain()
        session.rebuild_sent = True
        session.spawn_x = session.cur_x = session.build_center_x = x
        session.spawn_z = session.cur_z = session.build_center_z = z
        session.cur_level = level
        session._collision_ref = self.map_loader.collision
        session._loc_types_ref = self.map_loader._ensure_loc_types()
        self.map_loader.load_area(x, z, radius=80)

    def process(self, session):
        # --- World entity ride: root build area is frozen ---
        # While aboard a world entity the player's coords are instance
        # coords, but the client's ROOT build area must stay anchored at
        # the entity's root-world position (the dock). The capture
        # (login.txt Tick 12) sends NO rebuild at boarding — the raft
        # renders through REBUILD_WORLDENTITY_V2 alone. Rebuilding here
        # is what produced the second boat in the void.
        if getattr(session, "worldentity_ride", None) is not None:
            return
        # --- Region transition ---
        bx = ((session.build_center_x >> 3) - 6) << 3
        bz = ((session.build_center_z >> 3) - 6) << 3
        if (session.cur_x < bx + 16 or session.cur_x >= bx + 104 - 16 or
                session.cur_z < bz + 16 or session.cur_z >= bz + 104 - 16):
            mgr = get_region_manager()
            instanced = in_instance_area(session.cur_x) and mgr is not None
            if instanced:
                # Dynamic map — client copies static zones per the
                # manager's zone-copy map (REBUILD_REGION_V2).
                rebuild = rebuild_region(session.cur_x, session.cur_z, mgr.zone_copy_at)
                context = "REBUILD_REGION_DYNAMIC"
            else:
                rebuild = rebuild_normal(session.cur_x, session.cur_z)
                context = "REBUILD_REGION"
            send_packet(session, *rebuild, context)
            session.build_center_x = session.cur_x
            session.build_center_z = session.cur_z
            # The client rebuild wiped all zone modifications — clear
            # the zone processor's tracking so this tick's postTick
            # re-resets and replays persistent state (opened doors)
            # for every visible zone in the NEW build area.
            session.visible_zone_keys.clear()
            session.last_processed_zone = None
            # The client rebuild wipes its NPC slot array — the next
            # NPC_INFO must start from zero tracked NPCs or the count
            # field mismatches and the client overruns its array.
            npc_state = getattr(session, 'npc_info_state', None)
            if npc_state is not None:
                npc_state.reset()
            if not instanced:
                # Instance collision was written by the region copy —
                # there are no cache mapsquares at instance coords.
                self.map_loader.load_area(session.cur_x, session.cur_z, radius=80)
            logger.info(
                f"[{session.username}] Region transition → "
                f"build_center=({session.cur_x},{session.cur_z})"
            )
