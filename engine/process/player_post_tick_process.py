"""Prepare shared player snapshots, deliver observer batches, then retire one-shot state."""
import logging

from net.session_output import send as send_packet
from engine.process.player_build_area_processor import reset_visible_zones, root_position
from net.player_info import build_tick_packets
from net.session_codecs import server_tick_end
from net.worldentity_info import build_worldentity_packets, select_boats
from api.npc.npc_info import encode_npc_info_for

logger = logging.getLogger("rsprox.posttick")

MAX_PENDING_OUTPUT_BYTES = 256 * 1024


def prepare_player_info(player, registry):
    """Publish the same movement and appearance state for players and bots."""
    info = player.player_info_state
    info._cur_x, info._cur_z, info._cur_level = player.cur_x, player.cur_z, player.cur_level
    info.private_area = getattr(player, "private_area", None)
    info._running = player.running
    info._root_x, info._root_z, _ = root_position(player)
    registry.update_position(player.player_index, player.cur_level, player.cur_x, player.cur_z)
    info.prepare_tick()
    info._update_failed = False


def write_actor_updates(session, *, tick=None, npc_updates=None):
    """Commit observer trackers only after the complete actor batch is written."""
    initial = tick is None
    # Sailing uses one root for the active world, NPC origin and NPC add deltas.
    root = root_position(session)
    rebuild = None if initial else getattr(session, "pending_root_rebuild", None)
    pending = []
    npc_info = None if initial else encode_npc_info_for(session, npc_updates, *root, pending=pending)
    data = build_tick_packets(
        session.packet_writer, session.player_info_state, *root,
        build_center_x=session.build_center_x, build_center_z=session.build_center_z,
        tick_context="INITIAL_TICK" if initial else f"LOOP_TICK#{tick}",
        npc_info=npc_info,
        worldentity_packets=build_worldentity_packets(session, pending=pending),
        pending=pending, root_rebuild=rebuild,
        # Regular ticks still have zone updates to send.
        include_tick_end=initial,
    )
    session.writer.write(data)
    for commit in pending:
        commit()
    if rebuild is not None:
        reset_visible_zones(session)
        session.pending_root_rebuild = None
    return data


class PlayerPostTickProcess:
    def __init__(self, zone_processor, player_registry,
                 logout_process, build_area, bus=None):
        self.zone_processor = zone_processor
        self.player_registry = player_registry
        self.logout_process = logout_process
        self.build_area = build_area
        self.bus = bus

    async def process(self, active, tick, npc_updates):
        self.update_protocol_info(active)
        if self.bus is not None:
            self.bus.publish_unbound("update_info", tick=tick)
        await self.process_post_tick(active, tick, npc_updates)
        self.clean_up_pending_updates(active)
        self.finalize_post_tick()

    def update_protocol_info(self, active):
        for session in active:
            if not session.logged_in:
                continue
            reason = "build_area_error"
            try:
                self.build_area.process(session)
                reason = "player_prepare_error"
                select_boats(session)
                prepare_player_info(session, self.player_registry)
            except Exception:
                # Unregister runs next cycle. Hide stale state from this cycle's observers.
                session.player_info_state._update_failed = True
                logger.exception("Observer preparation failed for %s (%s)", session.username, reason)
                self.logout_process.queue_logout(session, reason=reason)
        self.player_registry.prepare()

    async def process_post_tick(self, active, tick, npc_updates):
        """Encode & send for each session, then run the zone processor:
        transient flush to tracked visible zones, plus reset+persistent
        replay for zones that just became visible. End the tick after both
        (PlayerZoneUpdateProcessor.kt)."""
        for session in active:
            if not session.logged_in:
                continue
            try:
                await self._encode_player(session, tick, npc_updates)
                if not session.logged_in:
                    continue
                self.zone_processor.process(session, tick)
                send_packet(session, *server_tick_end(), f"LOOP_TICK#{tick}:TICK_END")
                transport = session.writer.transport
                if transport.get_write_buffer_size() > MAX_PENDING_OUTPUT_BYTES:
                    self.logout_process.queue_logout(session, reason="output_buffer_full")
                    transport.abort()
            except Exception:
                logger.exception("Tick output failed for %s", session.username)
                self.logout_process.queue_logout(session, reason="tick_output_error")

    async def _encode_player(self, session, tick: int, npc_updates):
        try:
            tick_data = write_actor_updates(session, tick=tick, npc_updates=npc_updates)
            session.ticks_sent += 1
            if session.ticks_sent <= 10 or session.ticks_sent % 100 == 0:
                logger.info(
                    f"[{session.username}] Tick {session.ticks_sent} "
                    f"(global={tick}): {len(tick_data)}B  "
                    f"hex={tick_data[:32].hex()}"
                )
        except (ConnectionResetError, BrokenPipeError):
            self.logout_process.queue_logout(session, reason="encode_connection_reset")
        except Exception as e:
            logger.error(f"[{session.username}] Tick error: {e}")
            self.logout_process.queue_logout(session, reason="encode_error")

    def clean_up_pending_updates(self, active):
        """Other observers still need these masks until all batches have been written."""
        for session in active:
            try:
                session.player_info_state.clear_pending()
            except Exception:
                logger.exception("Player cleanup failed for %s", session.username)
                self.logout_process.queue_logout(session, reason="player_cleanup_error")

    def finalize_post_tick(self):
        self.zone_processor.clear_pending_zone_updates()
        self.player_registry.post_update()
