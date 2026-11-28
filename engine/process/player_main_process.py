"""Per-player main step — OpenRune PlayerMainProcess.kt.

Phase 4 of the game_server.py decomposition (decomposition_plan_v3.md).
GameServer._process_tick_logic moved here as ``process(session, tick)``:
bus "player_tick" (queues/timers) + varp flush, unified interaction +
movement processing (NPC/loc/obj — one pipeline), player-vs-NPC combat,
and the music tick — then hands off to PlayerBuildAreaProcessor for
the region-transition check (extracted this same phase; rsmod runs it
as its own processor).

Body changes from the move (each one line, documented in the patch):
music calls go through the MusicSystem (self.music._music_tick /
_music_play_region — content/music_plugin.py, Phase 4) and the region
block is replaced by ``await self.build_area.process(session)``.
"""
import logging

from engine.game.movement import process_movement

logger = logging.getLogger("rsprox.playermain")


class PlayerMainProcess:
    def __init__(self, bus, combat_system, map_loader, music, build_area):
        self.bus = bus
        self.combat_system = combat_system
        self.map_loader = map_loader
        self.music = music
        self.build_area = build_area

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

        # --- NPC combat tick (rsmod: npcMain before playerMain) ---
        # NPC attacks run FIRST so any defend anim they set on the
        # player gets overwritten by the player's own attack anim
        # (which runs in process_interaction below).  This matches
        # rsmod's game cycle where npcMain.process() precedes
        # playerMain.process().  The rest of process_tick (deaths,
        # hit landing, retaliates, regen) stays after the player's
        # interaction — only the NPC swing loop moves here.
        self.combat_system.run_npc_combat(session, tick)

        # --- Unified interaction + movement ---
        # OpenRune PlayerInteractionProcessor: interleaves range-
        # checking, handler dispatch, and movement in a single pass.
        # NPC, loc, and obj interactions all run through it — the
        # dispatcher constructs an InteractionState for each.
        from engine.interact.interaction_processor import process_interaction
        process_interaction(session, self.map_loader, self.bus, tick)

        # --- Combat lifecycle (hits, retaliates, deaths — NOT attack loop) ---
        # attack_loop is retired: the interaction processor fires the
        # combat handler when in range.  process_tick still runs for
        # hit landing, retaliation, death processing, regen, NvP.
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

        # --- Region transition (PlayerBuildAreaProcessor) ---
        await self.build_area.process(session)
