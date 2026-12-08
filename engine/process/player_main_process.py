"""Per-player gameplay simulation before protocol preparation."""
import logging

logger = logging.getLogger("rsprox.playermain")


class PlayerMainProcess:
    def __init__(self, bus, combat_system, map_loader, music):
        self.bus = bus
        self.combat_system = combat_system
        self.map_loader = map_loader
        self.music = music

    async def process(self, session, tick: int):  # session: game_server.PlayerSession
        """Phase 1: game logic that modifies shared world state (NPCs).

        Runs for ALL players before any encoding begins, so every
        observer sees the same NPC effects this tick."""
        logger.debug(
            f"[{session.username}] _process_tick_logic(global_tick={tick}) called "
            f"rebuild_sent={session.rebuild_sent} fully_ready={session.fully_ready} "
            f"ticks_sent={session.ticks_sent} "
            f"packet_count_so_far={session.packet_writer.packet_count if session.packet_writer else '?'}"
        )

        # --- Player queues (rsmod: processQueues before timers) ---
        from engine.game.player_queue import process_queues
        process_queues(session)

        # --- Player timers (bus "player_tick") ---
        if self.bus.publish_unbound("player_tick", session=session,
                                    tick=tick):
            for prot, vpayload, desc in session.varps.flush_changed():
                pkt = session.packet_writer.send_raw(
                    prot, vpayload, context=desc)
                session.writer.write(pkt)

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
                    or target.player_index not in session.player_info_state._high_res_set):
                from engine.game.movement import clear_route
                session.follow_target = None
                clear_route(session)
            elif (session.target_x, session.target_z) != (target.cur_x, target.cur_z):
                from engine.interact.interaction_dispatcher import InteractionDispatcher
                from engine.game.player_queue import is_delayed
                if not is_delayed(session):
                    InteractionDispatcher._walk_adjacent(session, target.cur_x, target.cur_z)
        process_interaction(session, self.map_loader, self.bus, tick)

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
