# OpenRune-Server: api/game-process/src/main/kotlin/org/rsmod/api/game/process/player/PlayerPostTickProcess.kt
"""Prepare all players, run callbacks, freeze shared updates and deliver to all observers."""
import logging

from collections.abc import Set

from api.game_process.game_lifecycle import GameLifecycle
from api.player.hook.player_post_tick_hook import PlayerPostTickHook
from engine.game.entity.player_persistence_hints import PlayerPersistenceHints
from net.session_output import send as send_packet
from engine.process.player_build_area_processor import root_position
from net.player_info import build_tick_packets
from net.session_codecs import server_tick_end
from net.worldentity_info import build_worldentity_packets, select_boats
from api.npc.npc_info import encode_npc_info_for

logger = logging.getLogger("rsprox.posttick")

MAX_PENDING_OUTPUT_BYTES = 256 * 1024


class PlayerPostTickProcess:
    def __init__(self, zone_processor, player_registry,
                 logout_process, build_area, bus=None, *, post_tick_hooks: Set[PlayerPostTickHook]):
        self.post_tick_hooks = post_tick_hooks
        self.zone_processor = zone_processor
        self.player_registry = player_registry
        self.logout_process = logout_process
        self.build_area = build_area
        self.bus = bus

    async def process(self, active, tick, npc_updates):
        self.update_protocol_info(active)
        if self.bus is not None:
            self.bus.publish(GameLifecycle.UpdateInfo())
        self.process_player_hooks(active)
        self.zone_processor.compute_enclosed_buffers()
        await self.process_post_tick(active, tick, npc_updates)
        self.clean_up_pending_updates(active)
        self.finalize_post_tick()

    # ------------------------------------------------------------------
    # Step 1 — updateProtocolInfo
    # ------------------------------------------------------------------

    def update_protocol_info(self, active):
        """Positions + per-player protocol prep, AFTER player main so
        movement has set pending_walk_dir and cur_x/cur_z reflect this
        tick's final position."""
        for session in active:
            if not session.logged_in:
                continue
            try:
                self.build_area.process(session)
            except Exception:
                logger.exception("Build-area update failed for %s", session.username)
                self.logout_process.queue_logout(session, reason="build_area_error")
                continue
            pi = session.player_info_state
            pi._cur_x = session.cur_x
            pi._cur_z = session.cur_z
            pi._cur_level = session.cur_level
            pi._running = session.running
            # SL6b: root presence for the player-visibility rule —
            # the ride anchor while aboard (instance cur coords can
            # never satisfy a root distance check), cur ashore.
            pi._root_x, pi._root_z, _ = root_position(session)
            self.player_registry.update_position(
                session.slot_id, session.cur_level,
                session.cur_x, session.cur_z)
            # SL6a: per-observer boat selection — AFTER
            # integrate_boats (game cycle: poses are post-step),
            # BEFORE any encode. Fills the tracker's pending
            # adds/removals, queues entity sections/events on the
            # info state, publishes _we_tracked for the SL6b rule.
            try:
                select_boats(session)
                pi.prepare_tick()
                pi._update_failed = False
            except Exception:
                pi._update_failed = True
                logger.exception("Player preparation failed for %s", session.username)
                self.logout_process.queue_logout(session, reason="player_prepare_error")
        self.player_registry.prepare()

    # ------------------------------------------------------------------
    # Step 2 — processPostTick
    # ------------------------------------------------------------------

    def process_player_hooks(self, active):
        for session in active:
            if not session.logged_in:
                continue
            try:
                with PlayerPersistenceHints.enter(session.player):
                    for hook in self.post_tick_hooks:
                        hook.on_post_tick(session.player)
            except Exception:
                logger.exception("Post-tick hook failed for %s", session.username)
                self.logout_process.queue_logout(session, reason="post_tick_hook_error")

    async def process_post_tick(self, active, tick, npc_updates):
        """Encode & send for each session, then run the zone processor:
        transient flush to tracked visible zones, plus reset+persistent
        replay for zones that just became visible. End the tick after both
        (PlayerZoneUpdateProcessor.kt)."""
        for session in active:
            if not session.logged_in:
                continue
            try:
                with PlayerPersistenceHints.enter(session.player):
                    await self._encode_player(session, tick, npc_updates)
                    if not session.logged_in:
                        continue
                    self.zone_processor.process(session)
                    send_packet(session, *server_tick_end(), f"LOOP_TICK#{tick}:TICK_END")
                    transport = session.writer.transport
                    if transport.get_write_buffer_size() > MAX_PENDING_OUTPUT_BYTES:
                        self.logout_process.queue_logout(session, reason="output_buffer_full")
                        transport.abort()
            except Exception:
                logger.exception("Tick output failed for %s", session.username)
                self.logout_process.queue_logout(session, reason="tick_output_error")

    async def _encode_player(self, session, tick: int, npc_updates):  # session: game_server.PlayerSession
        """Phase 2: encode and send packets (reads shared world state).

        Runs for ALL players after all game logic is done, so every
        observer sees every NPC effect from this tick."""
        try:
            # ROOT-RELATIVE PRESENCE — one value, three consumers: the
            # root SET_ACTIVE_WORLD level, NPC_UPDATE_ORIGIN, and the
            # NPC selection/add-delta base. While riding a world entity
            # the player's cur coords/level are entity-world values; the
            # root world runs off the entity's root position and level.
            # Capture (boarding.txt, SAW filter on): root SAW is level=0
            # on the embark tick and every tick aboard; origin is the
            # boat root (3053,3193); selection anchors there too (tick
            # 18 dels crew_woman3, 16 tiles from the boat — outside the
            # 15-tile render distance). All three MUST share one value
            # or the client reconstructs NPC adds against the wrong
            # base — the "NPCs on the water" displacement.
            root_x, root_z, root_level = root_position(session)
            root_rebuild = getattr(session, "pending_root_rebuild", None)
            # No await between staging and write. A failed batch drops all callbacks.
            pending = []
            tick_data = build_tick_packets(
                session.packet_writer,
                session.player_info_state,
                root_x,
                root_z,
                root_level,
                build_center_x=session.build_center_x,
                build_center_z=session.build_center_z,
                tick_context=f"LOOP_TICK#{tick}",
                npc_info=encode_npc_info_for(session, npc_updates,
                                             root_x, root_z, root_level, pending=pending),
                worldentity_packets=build_worldentity_packets(session, pending=pending),
                pending=pending,
                root_rebuild=root_rebuild,
                include_tick_end=False,
            )
            session.writer.write(tick_data)
            for commit in pending:
                commit()
            if root_rebuild is not None:
                session.pending_root_rebuild = None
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

    # ------------------------------------------------------------------
    # Step 3 — cleanUpPendingUpdates
    # ------------------------------------------------------------------

    def clean_up_pending_updates(self, active):
        """Clear one-shot player state after observer encoding."""
        for session in active:
            session.pending_step_count = 0
            session.player_info_state.clear_pending()

    # ------------------------------------------------------------------
    # Step 4 — finalizePostTick
    # ------------------------------------------------------------------

    def finalize_post_tick(self):
        """Drop the consumed zone queue and roll registry positions for
        next tick's delta computation."""
        self.zone_processor.clear_enclosed_buffers()
        self.zone_processor.clear_pending_zone_updates()
        self.player_registry.post_update()
