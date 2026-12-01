"""Game cycle and its 600 ms scheduler."""
import asyncio
import time
import logging
from typing import Optional

from engine.process.player_route_request_process import PlayerRouteRequestProcess

logger = logging.getLogger(__name__)


class GameCycle:
    """Run the game phases in order for each cycle."""

    def __init__(self, npc_world, loc_world, logout_process,
                 input_process, main_process, post_tick_process,
                 players, login_process=None):
        self.npc_world = npc_world
        self.loc_world = loc_world
        self.logout_process = logout_process
        self.login_process = login_process
        self.input_process = input_process
        self.main_process = main_process
        self.route_request_process = PlayerRouteRequestProcess(
            getattr(main_process, "map_loader", None), logout_process)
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
        deadline = time.monotonic()
        while self._running:
            deadline += 0.6
            await self.run_cycle()

            # Keep an absolute cadence, resynchronising after a full tick of lag.
            now = time.monotonic()
            sleep_time = deadline - now
            if sleep_time < -0.6:
                deadline = now
            await asyncio.sleep(max(0, sleep_time))

    async def run_cycle(self):
        """Advance one production cycle without waiting for the scheduler."""
        active = await self._pre_tick()
        self.tick += 1
        await self._post_tick(active)

    async def _pre_tick(self):
        from api.instances.instance_manager import get_instance_manager
        from content.skills.sailing.sailing_boat import integrate_boats

        active = [
            session for session in self._players.values()
            if session.logged_in and session.fully_ready
        ]

        # OpenRune runs the input phase for every player before NPC and player main.
        for session in active:
            if session.logged_in:
                self.input_process.process(session)

        self.route_request_process.process(active)
        self.npc_world.process_tick(self.tick)

        # Reclaim before build-area processing so eviction rebuilds land this cycle.
        instance_manager = get_instance_manager()
        if instance_manager is not None:
            instance_manager.tick_reclaim(self.tick)

        for session in active:
            if not session.logged_in:
                continue
            try:
                await self.main_process.process(session, self.tick)
            except Exception:
                logger.exception("Tick logic error for %s", session.username)

        active = [session for session in active if session.logged_in]
        # Encode using each boat's post-movement pose.
        integrate_boats(active, self.tick)
        # Remove logged-out players from the registry before observer updates.
        self.logout_process.process()
        if self.login_process is not None:
            active.extend(self.login_process.process())
        return [session for session in active if session.logged_in]

    async def _post_tick(self, active):
        from engine.game.ground_obj import get_ground_objs

        # Finish shared world updates before any observer encodes the cycle.
        self.loc_world.process_reverts(self.tick, active)
        ground_objs = get_ground_objs()
        if ground_objs is not None:
            ground_objs.tick(self.tick)

        self.post_tick_process.update_protocol_info(active)
        await self.post_tick_process.process_post_tick(active, self.tick)
        self.post_tick_process.clean_up_pending_updates(active)
        self.post_tick_process.finalize_post_tick()
