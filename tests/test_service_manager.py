"""OpenRune service ordering, rollback, drain, cancellation and world ownership."""
import asyncio
from collections.abc import Set
from concurrent.futures import ThreadPoolExecutor
from contextlib import chdir
from tempfile import TemporaryDirectory
from threading import Event, get_ident
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock, patch

from api.db.jdbc.game_connection import GameConnection
from engine.plugin.module.plugin_module import PluginModule
from server.app.game_server_module import GameServerModule
from server.services.concurrent.scheduled_drain_service import ScheduledDrainService
from server.services.concurrent.scheduled_listener_service import ScheduledListenerService
from server.services.listener_service import ListenerService
from server.services.resource_service import ResourceService
from server.services.service import Service
from server.services.service_manager import ServiceManager


class Database(ResourceService):
    def __init__(self):
        self.log = []
        self.open = False

    async def startup(self):
        self.open = True

    async def shutdown(self):
        self.open = False
        self.log.append("database closed")

    def save(self, player):
        if not self.open:
            raise RuntimeError("database closed")
        self.log.append(f"saved {player}")


class Saver(Service):
    def __init__(self, database: Database):
        self.database = database

    async def startup(self):
        pass

    async def shutdown(self):
        for name in ("alice", "bob"):
            await asyncio.sleep(.005)
            self.database.save(name)


class Services(PluginModule):
    def bind(self, bindings):
        bindings.bind(Database, Database)
        bindings.add_set_binding(Service, Database)
        bindings.add_set_binding(Service, Saver)


def manager(*services):
    return ServiceManager.create(dict.fromkeys(services).keys())


class Scheduled:
    def __init__(self):
        self.trace = []
        self.running = Event()
        self.runs = 0

    def record(self, phase):
        self.trace.append((phase, get_ident()))

    async def startup(self):
        self.record("startup")

    async def shutdown(self):
        self.record("shutdown")

    def create_executor(self):
        self.executor = ThreadPoolExecutor(max_workers=1)
        return self.executor

    async def setup(self):
        self.record("setup")

    async def run(self):
        if not self.runs:
            self.record("run")
        self.runs += 1
        self.running.set()
        await asyncio.sleep(.005)


class Drain(Scheduled, ScheduledDrainService):
    pass


class Game(Scheduled, ScheduledListenerService):
    async def signal_startup(self):
        self.record("start signal")

    async def signal_shutdown(self):
        self.record("stop signal")


class ServiceManagerTests(IsolatedAsyncioTestCase):
    async def test_injected_worlds_close_resources_only_after_final_saves(self):
        self.enterContext(chdir(self.enterContext(TemporaryDirectory())))
        connect = self.enterContext(patch.object(GameConnection, "connect", autospec=True))
        connections = [Mock(closed=False), Mock(closed=False)]
        connect.side_effect = connections
        self.enterContext(patch("api.db.jdbc.game_database.FlywayMigrator"))
        scan = SimpleNamespace(implementations=lambda base: [Services])
        worlds = [GameServerModule.create_injector(None, scan) for _ in range(2)]
        a, b = [ServiceManager.create(world.get(Set[Service])) for world in worlds]
        first, second = [world.get(Database) for world in worlds]
        for m in (a, b):
            self.assertIsInstance(await m.await_startup(), m.StartResult.Healthy)
        a.shutdown()
        a.shutdown()
        results = await asyncio.gather(a.await_shutdown(), a.await_shutdown())
        self.assertCountEqual([type(r) for r in results],
                              [a.ShutdownResult.Clean, a.ShutdownResult.AlreadyShutDown])
        self.assertEqual(first.log, ["saved alice", "saved bob", "database closed"])
        self.assertEqual(second.log, [])
        self.assertTrue(second.open)
        connections[0].close.assert_called_once()
        connections[1].close.assert_not_called()
        b.shutdown()
        self.assertIsInstance(await b.await_shutdown(), b.ShutdownResult.Clean)
        self.assertEqual(second.log, first.log)
        connections[1].close.assert_called_once()

    async def test_shutdown_failure_still_closes_resources(self):
        class Failing(Saver):
            async def shutdown(self):
                raise RuntimeError("shutdown failed")

        database = Database()
        m = manager(database, Failing(database))
        await m.await_startup()
        m.shutdown()
        result = await m.await_shutdown(1, 1, 5)
        self.assertIsInstance(result, m.ShutdownResult.Report)
        self.assertEqual([str(error) for error in result.errors], ["shutdown failed"])
        self.assertEqual(database.log, ["database closed"])

    async def test_saver_keeps_running_until_scheduled_logout_signal_finishes(self):
        saver = Drain()

        class Logout(Game):
            async def signal_shutdown(self):
                await super().signal_shutdown()
                target = saver.runs + 3
                async with asyncio.timeout(1):
                    while saver.runs < target:
                        await asyncio.sleep(.005)
                self.saved = True

        game = Logout()
        m = manager(saver, game)
        self.assertIsInstance(await m.await_startup(), m.StartResult.Healthy)
        m.shutdown()
        self.assertIsInstance(await m.await_shutdown(2, 2, 2), m.ShutdownResult.Clean)
        self.assertTrue(game.saved)
        self.assertNotEqual(saver.trace[1][1], game.trace[1][1])
        for service in (saver, game):
            with self.assertRaises(RuntimeError):
                service.executor.submit(lambda: None)
            self.assertEqual(service.trace[-1], ("shutdown", get_ident()))

    async def test_signals_before_scheduled_setup_with_thread_affinity(self):
        events = []

        class Observer(ListenerService):
            async def startup(self):
                await asyncio.sleep(.005)
                events.append("ready")

            async def signal_startup(self):
                events.append("listener started")

            async def signal_shutdown(self):
                events.append("listener stopping")

            async def shutdown(self):
                events.append("listener stopped")

        class Worker(Game):
            async def signal_startup(self):
                await super().signal_startup()
                events.append("scheduled started")

            async def signal_shutdown(self):
                await super().signal_shutdown()
                events.append("scheduled stopping")

        game = Worker()
        m = manager(game, Observer())
        self.assertIsInstance(await m.await_startup(), m.StartResult.Healthy)
        try:
            self.assertTrue(await asyncio.to_thread(game.running.wait, 1))
        finally:
            m.shutdown()
            result = await m.await_shutdown()
        self.assertIsInstance(result, m.ShutdownResult.Clean)
        self.assertEqual(events, ["ready", "listener started", "scheduled started",
                                  "listener stopping", "scheduled stopping", "listener stopped"])
        worker = game.trace[1][1]
        self.assertNotEqual(worker, get_ident())
        self.assertEqual(game.trace, [("startup", get_ident()), ("start signal", worker),
                                      ("setup", worker), ("run", worker), ("stop signal", worker),
                                      ("shutdown", get_ident())])

    async def test_failed_start_includes_failed_service_and_waits_for_siblings(self):
        class Failing(Database):
            async def startup(self):
                raise ValueError("boom")

        class Late(Database):
            async def startup(self):
                await asyncio.sleep(.01)
                await super().startup()

        broken, late = Failing(), Late()
        m = manager(broken, late)
        result = await m.await_startup()
        self.assertIsInstance(result, m.StartResult.Error)
        self.assertIsInstance(result, m.StartResult.Clean)
        self.assertEqual(str(result.throwable), "boom")
        self.assertFalse(late.open)
        self.assertEqual(late.log, broken.log)
        self.assertEqual(broken.log, ["database closed"])

    async def test_failed_scheduled_signal_closes_executor_and_reports_lingering_service(self):
        class Broken(Game):
            async def signal_startup(self):
                raise ValueError("start")

            async def shutdown(self):
                raise RuntimeError("stop")

        game, other = Broken(), Database()
        m = manager(game, other)
        result = await m.await_startup()
        self.assertIsInstance(result, m.StartResult.Lingering)
        self.assertEqual(result.pending, (game,))
        self.assertEqual((str(result.throwable), str(result.shutdown_ex)), ("start", "stop"))
        self.assertFalse(other.open)
        self.assertFalse(game.running.is_set())
        with self.assertRaises(RuntimeError):
            game.executor.submit(lambda: None)

    async def test_partial_executor_creation_rolls_back(self):
        class Broken(Drain):
            def create_executor(self):
                raise RuntimeError("executor failed")

        first, second = Drain(), Broken()
        m = manager(first, second)
        result = await m.await_startup()
        self.assertIsInstance(result, m.StartResult.Clean)
        self.assertEqual(str(result.throwable), "executor failed")
        self.assertEqual(first.trace, second.trace)
        self.assertEqual(first.trace[-1][0], "shutdown")
        with self.assertRaises(RuntimeError):
            first.executor.submit(lambda: None)

    async def test_background_failure_requests_shutdown(self):
        class Failing(Game):
            async def run(self):
                raise RuntimeError("run failed")

        game = Failing()
        m = manager(game)
        self.assertIsInstance(await m.await_startup(), m.StartResult.Healthy)
        result = await asyncio.wait_for(m.await_shutdown(), 2)
        self.assertIsInstance(result, m.ShutdownResult.Report)
        self.assertEqual([str(e) for e in result.errors], ["run failed"])
        self.assertEqual(game.trace[-1][0], "shutdown")

    async def test_signal_timeout_still_cancels_scheduled_work_and_closes_database(self):
        class Slow(Game):
            async def signal_shutdown(self):
                await asyncio.sleep(10)

        game, db = Slow(), Database()
        m = manager(game, db)
        await m.await_startup()
        m.shutdown()
        result = await m.await_shutdown(.05, 1, 1)
        self.assertIsInstance(result, m.ShutdownResult.Report)
        self.assertIsInstance(result.errors[0], TimeoutError)
        self.assertEqual(db.log, ["database closed"])
        self.assertEqual(game.trace[-1][0], "shutdown")

    async def test_listener_start_failure_prevents_executor_creation(self):
        class Broken(Database, ListenerService):
            async def signal_startup(self):
                raise RuntimeError("listener startup")

            async def signal_shutdown(self):
                self.log.append("unexpected signal")

        listener, game = Broken(), Game()
        m = manager(listener, game)
        result = await m.await_startup()
        self.assertIsInstance(result, m.StartResult.Clean)
        self.assertEqual(str(result.throwable), "listener startup")
        self.assertFalse(hasattr(game, "executor"))
        self.assertEqual(listener.log, ["database closed"])
        self.assertEqual(game.trace, [("startup", get_ident()), ("shutdown", get_ident())])

    async def test_listener_error_does_not_skip_scheduled_signals_or_resource_cleanup(self):
        class Broken(Database, ListenerService):
            async def signal_startup(self):
                pass

            async def signal_shutdown(self):
                raise RuntimeError("listener shutdown")

        listener, game = Broken(), Game()
        m = manager(listener, game)
        await m.await_startup()
        m.shutdown()
        result = await m.await_shutdown()
        self.assertEqual([str(e) for e in result.errors], ["listener shutdown"])
        self.assertIn("stop signal", dict(game.trace))
        self.assertEqual(listener.log, ["database closed"])

    async def test_final_shutdown_timeout_reports_error_and_cancels_remaining_work(self):
        class Slow(Database):
            async def shutdown(self):
                try:
                    await asyncio.sleep(5)
                finally:
                    self.log.append("cancelled")

        database = Slow()
        m = manager(database)
        await m.await_startup()
        m.shutdown()
        result = await m.await_shutdown(1, 1, .05)
        self.assertIsInstance(result.errors[0], TimeoutError)
        self.assertEqual(database.log, ["cancelled"])

    async def test_cancellation_during_startup_does_not_leave_services_open(self):
        entered = asyncio.Event()

        class Paused(Database):
            async def startup(self):
                await super().startup()
                entered.set()
                await asyncio.sleep(5)

        database = Paused()
        m = manager(database)
        task = asyncio.create_task(m.await_startup())
        await asyncio.wait_for(entered.wait(), 1)
        task.cancel()
        result = await task
        self.assertIsInstance(result, m.StartResult.Clean)
        self.assertIsInstance(result.throwable, asyncio.CancelledError)
        self.assertFalse(database.open)

    async def test_waiter_cancellation_does_not_request_shutdown_for_other_worlds(self):
        first, second = Drain(), Drain()
        a, b = manager(first), manager(second)
        await asyncio.gather(a.await_startup(), b.await_startup())
        try:
            waiter = asyncio.create_task(a.await_shutdown())
            await asyncio.sleep(0)
            waiter.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await waiter
            await asyncio.to_thread(a.shutdown)
            self.assertIsInstance(await a.await_shutdown(), a.ShutdownResult.Clean)
            runs = second.runs
            async with asyncio.timeout(1):
                while second.runs == runs:
                    await asyncio.sleep(.005)
            self.assertNotIn("shutdown", dict(second.trace))
        finally:
            for m in (a, b):
                m.shutdown()
                await m.await_shutdown()

    async def test_executor_failure_before_ready_rolls_back_started_services(self):
        from concurrent.futures import Future

        class FailedExecutor(ThreadPoolExecutor):
            def submit(self, fn, *args, **kwargs):
                job = Future()
                job.set_exception(RuntimeError("worker failed"))
                return job

        class Broken(Drain):
            def create_executor(self):
                return FailedExecutor(max_workers=1)

        service = Broken()
        m = manager(service)
        result = await asyncio.wait_for(m.await_startup(), 1)
        self.assertIsInstance(result, m.StartResult.Clean)
        self.assertEqual(str(result.throwable), "worker failed")
        self.assertEqual(service.trace[-1], ("shutdown", get_ident()))
