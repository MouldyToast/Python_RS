"""Per-player gameplay simulation before protocol preparation."""
import logging

from api.config.refs import varps
from api.stats.run_energy import finish_run_tick
from api.player_output.output import _flush_varps
from engine.game.player_queue import process_queues, process_timers
from engine.game.varbits import epoch_minute
from engine.process.player_area_processor import process_player_areas

logger = logging.getLogger("rsprox.playermain")


class PlayerMainProcess:
    def __init__(self, bus, combat_system, map_loader, music, players=None):
        self.bus = bus
        self.combat_system = combat_system
        self.map_loader = map_loader
        self.music = music
        self.players = players

    async def process(self, session, tick: int):
        """Phase 1: game logic that modifies shared world state (NPCs).

        Runs for ALL players before any encoding begins, so every
        observer sees the same NPC effects this tick."""
        logger.debug(
            f"[{session.username}] _process_tick_logic(global_tick={tick}) called "
            f"rebuild_sent={session.rebuild_sent} fully_ready={session.fully_ready} "
            f"ticks_sent={session.ticks_sent} "
            f"packet_count_so_far={session.packet_writer.packet_count if session.packet_writer else '?'}"
        )

        session.ran_this_tick = False
        process_queues(session)
        if not session.logged_in:
            return
        session.varps.set_varp(varps.date_minutes, epoch_minute())
        self.bus.publish_unbound("player_tick", session=session, tick=tick)
        process_timers(session)
        if not session.logged_in:
            return
        _flush_varps(session)

        self.combat_system.process_player_combat_queue(session, tick)

        from engine.interact.interaction_processor import process_follow, process_interaction
        process_follow(session, self.players)
        process_interaction(session, self.map_loader, self.bus, tick)

        # --- Player death countdown, regeneration, and poison ---
        self.combat_system.process_tick(session, tick)

        self.music.tick(session)
        process_player_areas(session)
        if session.logged_in:
            finish_run_tick(session)
