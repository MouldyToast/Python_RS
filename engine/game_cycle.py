"""Game cycle and its 600 ms scheduler."""
from engine.world import current_world, world_scope
import asyncio
import time
import logging
from typing import Optional

from engine.process.controller_main_process import process_controllers
from engine.process.player_id_shuffle_process import PlayerIdShuffleProcess
from engine.process.player_route_request_process import PlayerRouteRequestProcess
from engine.process.world_post_tick_process import WorldPostTickProcess

logger = logging.getLogger(__name__)


class GameCycle:
    """Run the game phases in order for each cycle."""

    def __init__(self, npc_world, loc_world, logout_process,
                 input_process, main_process, post_tick_process,
                 players, login_process=None, bus=None, combat_system=None, *, boat_tick=None, world=None):
        self.world = world if world is not None else current_world()
        self.npc_world = npc_world
        self.loc_world = loc_world
        self.world_post_tick_process = WorldPostTickProcess(npc_world, loc_world, self.world)
        self.bus = bus
        self.combat_system = combat_system
        self.boat_tick = boat_tick
        self.logout_process = logout_process
        self.login_process = login_process
        self.player_shuffle = PlayerIdShuffleProcess()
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
        with world_scope(self.world):
            self.loc_world.begin_cycle(self.tick + 1)
            if self.world.instance_manager is not None:
                for area in self.world.instance_manager.sessions.values():
                    if area.loc_world is not None:
                        area.loc_world.begin_cycle(self.tick + 1)
            if self.bus is not None:
                self.bus.publish_unbound("start_cycle", tick=self.tick)
            active = await self._pre_tick()
            self.tick += 1
            if self.bus is not None:
                self.bus.publish_unbound("late_cycle", tick=self.tick)
            await self._post_tick(active)
            if self.bus is not None:
                self.bus.publish_unbound("end_cycle", tick=self.tick)

    async def _pre_tick(self):
        self.npc_world.process_world_main(self.tick)
        self.player_shuffle.process()
        active = self.player_shuffle.active_players(self._players)

        # OpenRune runs the input phase for every player before NPC and player main.
        for session in active:
            if session.logged_in:
                self.input_process.process(session)

        self.route_request_process.process(active)
        pending = self.combat_system.pending_npcs(active) if self.combat_system is not None else ()
        finished_deaths = self.npc_world.process_tick(self._players.values(), pending)
        if self.combat_system is not None:
            combatants = [session for session in active if session.logged_in]
            if combatants and self.bus is not None:
                self.bus.publish_unbound("npc_combat_participants",
                                         participants=combatants)
            self.combat_system.process_npc_main(combatants, self.tick, finished_deaths)

        process_controllers(self.world.instance_manager, self.tick)

        for session in active:
            if not session.logged_in:
                continue
            try:
                await self.main_process.process(session, self.tick)
            except Exception:
                logger.exception("Tick logic error for %s", session.username)

        active = [session for session in active if session.logged_in]
        # Encode using each boat's post-movement pose.
        if self.boat_tick is not None:
            self.boat_tick(active, self.tick)
        # Remove logged-out players from the registry before observer updates.
        self.logout_process.process()
        if self.login_process is not None and self.login_process.process():
            # New observers join in slot order, after this cycle's gameplay.
            return self.player_shuffle.active_players(self._players)
        return [session for session in active if session.logged_in]

    async def _post_tick(self, active):
        npc_updates = self.world_post_tick_process.process(active, self.tick)
        await self.post_tick_process.process(active, self.tick, npc_updates)
