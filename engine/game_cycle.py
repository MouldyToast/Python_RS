"""Game tick loop — OpenRune GameCycle.kt equivalent.

Phase 1 of the game_server.py decomposition (decomposition_plan_v2.md):
the 600ms preTick/postTick loop, moved verbatim out of GameServer.

The per-player steps (playerInput+playerMain logic, postTick encode)
are still GameServer methods for now — they are injected as callables
until Phases 2-5 give them processor homes. GameServer keeps thin
delegating start_tick_loop/stop_tick_loop shims, so main.py and content
code see no change.

The mapClock (``tick``) now lives here; GameServer exposes it via a
read-only ``tick`` property (content code reads ``server.tick``).
"""
import asyncio
import time
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class GameCycle:
    """OpenRune GameCycle: preTick -> mapClock -> postTick, every 600ms.

    Constructed with the collaborators the loop actually touches, plus
    two callables for the per-player steps (Phases 2-5 will replace
    these with processor objects):

      All per-player steps now live in processor objects; the cycle is
    pure ordering, mirroring GameCycle.kt.
    """

    def __init__(self, npc_world, loc_world, logout_process,
                 input_process, main_process, post_tick_process,
                 players):
        self.npc_world = npc_world
        self.loc_world = loc_world
        self.logout_process = logout_process
        self.input_process = input_process
        self.main_process = main_process
        self.post_tick_process = post_tick_process
        self._players = players          # live dict, owned by GameServer
        self.tick: int = 0               # current mapClock — R3 combat vars
        self._running = False
        self._tick_task: Optional[asyncio.Task] = None

    async def start(self):
        """Start the 600ms game tick loop."""
        self._running = True
        self._tick_task = asyncio.create_task(self._tick_loop())
        logger.info("Game tick loop started (600ms)")

    async def stop(self):
        self._running = False
        if self._tick_task:
            self._tick_task.cancel()

    async def _tick_loop(self):
        """Main game loop — runs every 600ms."""
        tick_count = 0
        # Absolute schedule. Ticks target `deadline`, which advances by a
        # fixed 600ms regardless of how long any individual tick took, so
        # a late tick is repaid by the next one sleeping less instead of
        # pushing every subsequent tick back. The previous
        # sleep(0.6 - elapsed) form had no absolute reference and leaked
        # asyncio.sleep overshoot, pre-tick lateness and overrun, all
        # permanently.
        deadline = time.monotonic()
        while self._running:
            start = time.monotonic()
            deadline += 0.6
            tick_count += 1
            self.tick = tick_count       # R3: expose as mapClock

            # ---- preTick (OpenRune GameCycle ordering) ----

            # playerLogout — drain queued disconnects FIRST, so removed
            # players are gone from _players and the registry before
            # any logic or encode runs this tick. (OpenRune runs
            # playerLogout as a preTick step; ours runs at the top.)
            self.logout_process.process()

            # npcMain — NPC AI (respawns, regen, wander). Movement from
            # AI and from player combat (Phase 1 chases) accumulates on
            # npc.moved/move_dir until npc_world.post_tick() clears it.
            self.npc_world.process_tick(tick_count)

            # Instance lifecycle (OpenRune InstanceTickScript →
            # manager.tickReclaim): occupant reconciliation, timed-
            # arena/grace countdowns, reclaim expiry. Runs before the
            # player main loop so eviction telejumps get their rebuild
            # in this same tick's build-area pass.
            from api.instances.instance_manager import get_instance_manager
            _inst_mgr = get_instance_manager()
            if _inst_mgr is not None:
                _inst_mgr.tick_reclaim(tick_count)

            # Two-phase tick: all game logic first, then all encoding.
            # Without this, the first player processed misses NPC effects
            # set by later players' combat (interleaved encode bug).
            active = [s for s in self._players.values()
                       if s.logged_in and s.fully_ready]

            # playerInput + playerMain (modifies shared state).
            # input.process = previousCoords snapshot (moved to its
            # OpenRune home); main.process = queues/movement/combat/
            # music + build-area check (PlayerMainProcess.kt).
            for session in active:
                self.input_process.process(session)
                try:
                    await self.main_process.process(session, tick_count)
                except Exception as e:
                    logger.error(
                        f"Tick logic error for {session.username}: "
                        f"{type(e).__name__}: {e}", exc_info=True)

            # Boat kinematics (sailing SL1) — integrate every riding
            # session's boat pose AFTER playerMain (helm clicks /
            # debug commands set the targets this tick; the first
            # movement step lands the same tick, capture T429) and
            # BEFORE the playerPostTick encode (WE INFO, NPC origin
            # and every worldentity_ride consumer read the post-step
            # pose). Inline import per the instance-manager precedent
            # above.
            from content.skills.sailing.sailing_boat import integrate_boats
            integrate_boats(active, tick_count)

            # ---- postTick ----
            # worldPostTick FIRST (rsmod GameCycle.postTick:
            # worldPostTick -> playerPostTick; WorldPostTickProcess ->
            # entityLifecycle -> locRepo.processDurations). Fired loc
            # reverts land in the Pattern 2 queue here and flush to
            # every observer in process_post_tick below — same tick.
            self.loc_world.process_reverts(tick_count, active)

            # objRepo.processDurations equivalent — expire timed
            # ground items (rsmod WorldPostTickProcess →
            # entityLifecycle: locRepo then objRepo, same phase).
            from engine.game.ground_obj import get_ground_objs
            _gobjs = get_ground_objs()
            if _gobjs is not None:
                _gobjs.tick(tick_count)

            # playerPostTick (PlayerPostTickProcess.kt)
            self.post_tick_process.update_protocol_info(active)
            await self.post_tick_process.process_post_tick(active, tick_count)
            self.post_tick_process.clean_up_pending_updates(active)
            self.post_tick_process.finalize_post_tick()

            # Sleep to the tick's deadline. `deadline` advances by a fixed
            # 600ms per tick regardless of how long the tick took, so a
            # late tick is repaid by the next one sleeping less rather
            # than pushing every subsequent tick back. If we fall more
            # than a full tick behind, resynchronise instead of spinning
            # through a backlog of zero-sleep catch-up ticks, which would
            # starve the event loop and make the stall worse.
            now = time.monotonic()
            sleep_time = deadline - now
            if sleep_time <= 0:
                if sleep_time < -0.6:
                    deadline = now
                sleep_time = 0
            await asyncio.sleep(sleep_time)
