"""Per-player post-tick — OpenRune PlayerPostTickProcess.kt.

Phase 5 of the game_server.py decomposition (decomposition_plan_v3.md).
Owns the whole postTick half of the cycle as four named steps, called
in order by GameCycle (which now reads like GameCycle.kt):

  update_protocol_info(active)   — positions into PlayerInfoState +
                                   registry, per-player protocol prep,
                                   registry.prepare()
  process_post_tick(active, t)   — per player: encode & send (the
                                   moved GameServer._process_tick_encode,
                                   now ``_encode_player``), then the zone
                                   processor (transient flush + newly-
                                   visible reset/replay)
  clean_up_pending_updates(active) — clear one-shot player-info state;
                                   NPC tick state cleared here too (our
                                   npc fields ARE the encode source, so
                                   cleanup must follow player encoding,
                                   unlike OpenRune's worldPostTick)
  finalize_post_tick()           — drop the consumed zone queue, roll
                                   registry positions for next tick's
                                   delta computation

"""
import logging

from net.player_info import build_tick_packets
from net.worldentity_info import build_worldentity_packets, select_boats
from api.npc.npc_info import encode_npc_info_for

logger = logging.getLogger("rsprox.posttick")

MAX_PENDING_OUTPUT_BYTES = 256 * 1024


class PlayerPostTickProcess:
    def __init__(self, npc_world, zone_processor, player_registry,
                 logout_process, build_area, bus=None):
        self.npc_world = npc_world
        self.zone_processor = zone_processor
        self.player_registry = player_registry
        self.logout_process = logout_process
        self.build_area = build_area
        self.bus = bus

    async def process(self, active, tick):
        self.update_protocol_info(active)
        if self.bus is not None:
            self.bus.publish_unbound("update_info", tick=tick)
        await self.process_post_tick(active, tick)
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
            we_ride = getattr(session, "worldentity_ride", None)
            if we_ride is not None:
                pi._root_x, pi._root_z = we_ride[1], we_ride[2]
            else:
                pi._root_x, pi._root_z = session.cur_x, session.cur_z
            self.player_registry.update_position(
                session.player_index, session.cur_level,
                session.cur_x, session.cur_z)
            # SL6a: per-observer boat selection — AFTER
            # integrate_boats (game cycle: poses are post-step),
            # BEFORE any encode. Fills the tracker's pending
            # adds/removals, queues entity sections/events on the
            # info state, publishes _we_tracked for the SL6b rule.
            select_boats(session)
            pi.prepare_tick()
        self.player_registry.prepare()

    # ------------------------------------------------------------------
    # Step 2 — processPostTick
    # ------------------------------------------------------------------

    async def process_post_tick(self, active, tick):
        """Encode & send for each session, then run the zone processor:
        transient flush to tracked visible zones, plus reset+persistent
        replay for zones that just became visible
        (PlayerZoneUpdateProcessor.kt)."""
        for session in active:
            if not session.logged_in:
                continue
            try:
                await self._encode_player(session, tick)
                if not session.logged_in:
                    continue
                self.zone_processor.process(session)
                transport = session.writer.transport
                if transport.get_write_buffer_size() > MAX_PENDING_OUTPUT_BYTES:
                    self.logout_process.queue_logout(session, reason="output_buffer_full")
                    transport.abort()
            except Exception as e:
                logger.error(f"Tick encode error for {session.username}: {e}")

    async def _encode_player(self, session, tick: int):  # session: game_server.PlayerSession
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
            we_ride = getattr(session, "worldentity_ride", None)
            if we_ride is not None:
                root_x, root_z, root_level = we_ride[1], we_ride[2], we_ride[3]
            else:
                root_x, root_z = session.cur_x, session.cur_z
                root_level = session.cur_level
            root_rebuild = getattr(session, "pending_root_rebuild", None)
            if root_rebuild is not None:
                # Mid-sail REBUILD_NORMAL_V2 (sailing SL4) — queued
                # by integrate_boats when the boat crossed the edge
                # threshold this tick; consumed exactly once and
                # encoded by build_tick_packets in the capture slot.
                session.pending_root_rebuild = None
            tick_data = build_tick_packets(
                session.packet_writer,
                session.player_info_state,
                root_x,
                root_z,
                root_level,
                build_center_x=session.build_center_x,
                build_center_z=session.build_center_z,
                tick_context=f"LOOP_TICK#{tick}",
                npc_info=encode_npc_info_for(session, self.npc_world,
                                             root_x, root_z, root_level),
                worldentity_packets=build_worldentity_packets(session),
                root_rebuild=root_rebuild,
            )
            session.writer.write(tick_data)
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
        """Clear one-shot state now that all observers have encoded.
        NPC tick state (hitsplats, anims, moved/move_dir) is cleared
        here too: our npc fields ARE the encode source (no separate
        protocol buffer like rsprot), so cleanup must run after player
        encoding, not before it as in OpenRune's worldPostTick."""
        for session in active:
            session.player_info_state.clear_pending()
            # Same-tick NPC anim arbitration (_play_npc_anim) — must be
            # dropped together with npc.anim_id, which npc_world.
            # post_tick() clears just below. rsmod packs the priority
            # INTO pendingSequence (EntitySeq(id, delay, priority)) and
            # zeroes the whole thing each cycle in Npc.kt:300, so the
            # priority cannot outlive its animation. This port keeps
            # them in separate places, so they must be cleared
            # together: left standing, the dict becomes a permanent
            # per-npc high-water mark and an NPC that has played its
            # attack anim (prio 2) can never play a defend anim
            # (prio 1) again.
            st = getattr(session, "combat", None)
            if st is not None:
                st.npc_anim_prio.clear()
        self.npc_world.post_tick()

    # ------------------------------------------------------------------
    # Step 4 — finalizePostTick
    # ------------------------------------------------------------------

    def finalize_post_tick(self):
        """Drop the consumed zone queue and roll registry positions for
        next tick's delta computation."""
        self.zone_processor.clear_pending_zone_updates()
        self.player_registry.post_update()
