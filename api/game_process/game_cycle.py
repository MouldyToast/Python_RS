# OpenRune-Server: api/game-process/src/main/kotlin/org/rsmod/api/game/process/GameCycle.kt
"""Game cycle and its 600 ms scheduler."""
import asyncio
import time
import logging
from typing import Optional

from api.game_process.game_lifecycle import GameLifecycle
from engine.game.map_clock import MapClock
from engine.process.controller_main_process import process_controllers
from api.game_process.player.player_route_request_process import PlayerRouteRequestProcess
from engine.process.world_post_tick_process import WorldPostTickProcess

logger = logging.getLogger(__name__)


class GameCycle:
    """Run the game phases in order for each cycle."""

    def __init__(self, map_clock: MapClock, npc_world, loc_world, logout_process,
                 input_process, main_process, post_tick_process,
                 players, login_process=None, bus=None, combat_system=None, *, boat_tick=None):
        self.npc_world = npc_world
        self.loc_world = loc_world
        self.world_post_tick_process = WorldPostTickProcess(npc_world, loc_world)
        self.bus = bus
        self.combat_system = combat_system
        self.boat_tick = boat_tick
        self.logout_process = logout_process
        self.login_process = login_process
        self.input_process = input_process
        self.main_process = main_process
        self.route_request_process = PlayerRouteRequestProcess(
            main_process.movement, logout_process)
        self.post_tick_process = post_tick_process
        self._players = players          # live dict, owned by GameServer
        self.map_clock = map_clock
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
            await self.tick()

            # Keep an absolute cadence, resynchronising after a full tick of lag.
            now = time.monotonic()
            sleep_time = deadline - now
            if sleep_time < -0.6:
                deadline = now
            await asyncio.sleep(max(0, sleep_time))

    async def tick(self):
        """Advance one production cycle without waiting for the scheduler."""
        if self.bus is not None:
            self.bus.publish(GameLifecycle.StartCycle())
        active = await self._pre_tick()
        self.map_clock.tick()
        if self.bus is not None:
            self.bus.publish(GameLifecycle.LateCycle())
        await self._post_tick(active)
        if self.bus is not None:
            self.bus.publish(GameLifecycle.EndCycle())

    async def _pre_tick(self):
        self.loc_world.begin_cycle(self.map_clock + 1)
        active = [
            session for session in self._players.values()
            if session.logged_in and session.fully_ready
        ]

        self.npc_world.pre_tick(self.map_clock.cycle)

        # OpenRune runs the input phase for every player before NPC and player main.
        for session in active:
            if session.logged_in:
                self.input_process.process(session)

        self.route_request_process.process(active)
        self.npc_world.process_tick()
        if self.combat_system is not None:
            combatants = [session for session in active if session.logged_in]
            if combatants and self.bus is not None:
                self.bus.publish_unbound("npc_combat_participants",
                                         participants=combatants)
            self.combat_system.process_npc_main(combatants, self.map_clock.cycle)

        process_controllers(self.map_clock.cycle, self.bus)

        for session in active:
            if not session.logged_in:
                continue
            try:
                await self.main_process.process(session)
            except Exception:
                self.logout_process.queue_logout(session, reason="main_error")
                logger.exception("Tick logic error for %s", session.username)

        active = [session for session in active if session.logged_in]
        # Encode using each boat's post-movement pose.
        if self.boat_tick is not None:
            self.boat_tick(active, self.map_clock.cycle)
        # Remove logged-out players from the registry before observer updates.
        self.logout_process.process()
        if self.login_process is not None:
            active.extend(self.login_process.process())
        return [session for session in active if session.logged_in]

    async def _post_tick(self, active):
        npc_updates = self.world_post_tick_process.process(active, self.map_clock.cycle)
        await self.post_tick_process.process(active, self.map_clock.cycle, npc_updates)
