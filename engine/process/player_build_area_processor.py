"""Build-area (region) transitions — OpenRune PlayerBuildAreaProcessor.kt.

Phase 4 of the game_server.py decomposition (decomposition_plan_v3.md).
The region-transition block moved verbatim out of _process_tick_logic:
when the player walks within 16 tiles of the 104x104 build-area edge,
send REBUILD_NORMAL_V2 centred on them, roll the build centre, clear
the zone processor's visibility tracking (the client rebuild wiped all
zone modifications — Phase 2's recovery), and load the surrounding
static map data. Called by PlayerMainProcess at the end of each
player's main step, mirroring rsmod's ordering (regions/buildAreas run
in updateProtocolInfo; ours must run before encode for the same-tick
rebuild + zone replay to reach the client together).
"""
import logging

from net.protocol_defs_r239 import (
    ServerProt, encode_rebuild_normal_v2, encode_rebuild_region_v2,
)
from api.instances.instance_region import in_instance_area, get_region_manager

logger = logging.getLogger("rsprox.buildarea")


class PlayerBuildAreaProcessor:
    PREFETCH_DISTANCE = 12

    def __init__(self, map_loader, xtea_store=None):
        self.map_loader = map_loader
        self._xtea_provider = (
            xtea_store.get_by_mapsquare if xtea_store is not None
            else None
        )

    async def process(self, session):
        # --- World entity ride: root build area is frozen ---
        # While aboard a world entity the player's coords are instance
        # coords, but the client's ROOT build area must stay anchored at
        # the entity's root-world position (the dock). The capture
        # (login.txt Tick 12) sends NO rebuild at boarding — the raft
        # renders through REBUILD_WORLDENTITY_V4 alone. Rebuilding here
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
                # manager's zone-copy map (REBUILD_REGION_V2, op 125).
                payload = encode_rebuild_region_v2(
                    session.cur_x, session.cur_z, mgr.zone_copy_at,
                    xtea_provider=self._xtea_provider,
                )
                packet = session.packet_writer.send_raw(
                    ServerProt.REBUILD_REGION_V2, payload,
                    context="REBUILD_REGION_DYNAMIC"
                )
            else:
                payload = encode_rebuild_normal_v2(session.cur_x, session.cur_z)
                packet = session.packet_writer.send_raw(
                    ServerProt.REBUILD_NORMAL_V2, payload, context="REBUILD_REGION"
                )
            session.writer.write(packet)
            await session.writer.drain()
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
        elif not in_instance_area(session.cur_x):
            x = self._upcoming_edge(session.cur_x, bx)
            z = self._upcoming_edge(session.cur_z, bz)
            if x != session.cur_x or z != session.cur_z:
                # A diagonal crossing can move the new centre along the other axis.
                self.map_loader.prefetch_area(x, z, radius=82 + self.PREFETCH_DISTANCE)

    def _upcoming_edge(self, coordinate, base):
        lower, upper = base + 16, base + 104 - 16
        if coordinate < lower + self.PREFETCH_DISTANCE:
            return lower - 2
        if coordinate >= upper - self.PREFETCH_DISTANCE:
            return upper + 1
        return coordinate
