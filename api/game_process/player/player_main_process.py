# OpenRune-Server: api/game-process/src/main/kotlin/org/rsmod/api/game/process/player/PlayerMainProcess.kt
"""Per-player gameplay simulation before protocol preparation."""
import logging

from engine.game.entity.player_persistence_hints import PlayerPersistenceHints

from api.player_output.output import _flush_varps
from api.player.ui.player_interface_extensions import close_subs
from api.player_output.ui_api import if_close
from api.player.vars.player_common_var_extensions import var_move_speed
from engine.game.entity.pathing_entity import advance_active_coroutine
from engine.game.map_clock import MapClock
from engine.game.player_queue import process_queues

logger = logging.getLogger("rsprox.playermain")


class PlayerMainProcess:
    def __init__(self, map_clock: MapClock, bus, combat_system, movement, music):
        self.map_clock = map_clock
        self.bus = bus
        self.combat_system = combat_system
        self.movement = movement
        self.music = music

    async def process(self, session):  # session: game_server.PlayerSession
        """Phase 1: game logic that modifies shared world state (NPCs).

        Runs for ALL players before any encoding begins, so every
        observer sees the same NPC effects this tick."""
        session.processed_map_clock = self.map_clock.cycle
        with PlayerPersistenceHints.enter(session.player):
            self._process_player(session, session.processed_map_clock)

    def _process_if_close_queue(self, session):
        ui = session.ui
        for target in tuple(ui.close_queue):
            if target in ui.close_queue:
                close_subs(session, target, self.bus)
        ui.close_queue.clear()

    def _process_if_close_modal(self, session):
        if session.ui.close_modal:
            session.ui.close_modal = False
            if_close(session, self.bus)
            _flush_varps(session)

    def _process_player(self, session, tick):
        if session.is_not_delayed:
            advance_active_coroutine(session)

        if session.interaction is None:
            info = session.player_info_state
            if info is not None and info.active_face_entity is not None:
                info.set_face_entity(-1)
        self._process_if_close_queue(session)
        self._process_if_close_modal(session)

        logger.debug(
            f"[{session.username}] _process_tick_logic(global_tick={tick}) called "
            f"rebuild_sent={session.rebuild_sent} fully_ready={session.fully_ready} "
            f"ticks_sent={session.ticks_sent} "
            f"packet_count_so_far={session.packet_writer.packet_count if session.packet_writer else '?'}"
        )

        # --- Player queues (rsmod: processQueues before timers) ---
        process_queues(session)

        # --- Player timers (bus "player_tick") ---
        if self.bus.publish_unbound("player_tick", session=session,
                                    tick=tick):
            _flush_varps(session)

        self.combat_system.process_player_combat_queue(session, tick)

        # --- Unified interaction + movement ---
        # OpenRune PlayerInteractionProcessor: interleaves range-
        # checking, handler dispatch, and movement in a single pass.
        # NPC, loc, and obj interactions all run through it — the
        # dispatcher constructs an InteractionState for each.
        from engine.interact.interaction_processor import process_interaction
        target = getattr(session, "follow_target", None)
        if target is not None:
            if (not target.logged_in or target.cur_level != session.cur_level
                    or target.slot_id not in session.player_info_state._high_res_set):
                from api.player.player_extensions import clear_route
                session.follow_target = None
                clear_route(session)
            elif session.is_not_delayed and session.route_destination.size <= 1:
                session.route_destination.clear()
                if session.coords != target.follow_coord:
                    session.move_speed = var_move_speed(session)
                    session.route_destination.add(target.follow_coord)
        process_interaction(session, self.movement, self.bus, tick)

        # --- Player death countdown, regeneration, and poison ---
        self.combat_system.process_tick(session, tick)

        # --- Music ---
        self.music._music_tick(session)
        if session.music_mode == 0:
            new_region = (session.cur_x >> 6) << 8 | (session.cur_z >> 6)
            if new_region != session.music_region:
                session.music_region = new_region
                self.music._music_play_region(session)

        # --- Multiway indicator (rsmod PlayerAreaProcessor →
        # MultiwayAreaScript) --- after movement so cur_x/cur_z are
        # final; sends varbit 4605 only on enter/exit state change.
        # Also covers instances: entering a multiway instance now
        # shows the crossed-swords icon, which the instance layer
        # never did on its own.
        from api.areas.multiway import update_multiway_indicator
        update_multiway_indicator(session)
