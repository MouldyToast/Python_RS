import asyncio
from collections.abc import Set
from concurrent.futures import ThreadPoolExecutor
from contextlib import chdir
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from unittest.mock import Mock, MagicMock, call, patch

from api.db.database import Database
from api.db.database_config import DatabaseConfig
from api.db.database_connection import DatabaseConnection
from api.db.jdbc.embedded_same_instance_postgres import EmbeddedSameInstancePostgres
from api.db.jdbc.game_connection import GameConnection
from api.db.jdbc.game_database import GameDatabase
from api.db.jdbc.game_database_service import GameDatabaseService
from api.db.util.database_rollback_exception import DatabaseRollbackException
from api.server_config.server_config import ServerConfig
from engine.plugin.scan.plugin_classpath_scan import PluginClasspathScan
from server.app.game_server_module import GameServerModule
from server.services.service import Service
from server.services.service_manager import ServiceManager


class SqlError(Exception):
    pass


class GameDatabaseTests(TestCase):
    def setUp(self):
        self.enterContext(patch.dict(sys.modules, psycopg=SimpleNamespace(Error=SqlError), jpype=None))
        self.config = DatabaseConfig("jdbc:postgresql://db/game", "user", "secret", False)
        self.settings = ServerConfig("game", 0, 243, "test", 255, ("gridmaster", "GRIDMASTER"))
        self.db = GameDatabase(Mock(get=Mock(return_value=self.config)),
                               Mock(get=Mock(return_value=self.settings)))
        self.connector = Mock(spec=GameConnection)
        self.connection = self.connector.connect.return_value
        self.connection.closed = False
        self.migrations = self.enterContext(patch("api.db.jdbc.game_database.FlywayMigrator"))

    def test_service_manager_rolls_back_failed_startup_without_closing_twice(self):
        service = GameDatabaseService(Mock(), self.connector, self.db)
        self.migrations.migrate.side_effect = ValueError("failed public migration")
        manager = ServiceManager.create({service})
        result = asyncio.run(manager.await_startup())
        self.assertIsInstance(result, ServiceManager.StartResult.Clean)
        self.assertIs(result.throwable, self.migrations.migrate.side_effect)
        self.connection.close.assert_called_once()
        self.migrations.migrate_world_types.assert_not_called()

    def test_migrate_before_publication_and_close_failed_attempt(self):
        with self.assertRaisesRegex(RuntimeError, "not initialized"):
            self.db.close()
        self.connection.rollback.side_effect = SqlError()
        self.migrations.migrate_world_types.side_effect = ValueError("failed mode")
        with self.assertRaisesRegex(ValueError, "failed mode"):
            self.db.connect(self.connector)
        self.assertEqual(self.migrations.mock_calls, [
            call.migrate(self.config.jdbc_url, "user", "secret"),
            call.migrate_world_types(self.config.jdbc_url, "user", "secret", ["gridmaster"]),
        ])
        self.assertEqual(self.connection.mock_calls, [call.rollback(), call.close()])
        with self.assertRaisesRegex(RuntimeError, "not initialized"):
            self.db.with_transaction_blocking(Mock())
        self.migrations.migrate_world_types.side_effect = None
        self.connector.connect.return_value = Mock(closed=False)
        self.db.connect(self.connector)
        self.connector.connect.return_value.commit.assert_called_once()
        with self.assertRaisesRegex(RuntimeError, "already initialized"):
            self.db.connect(self.connector)

    def test_transaction_and_rollback_failures_retain_both_causes_without_retry(self):
        self.db.connect(self.connector)
        initial = SqlError("secret")
        rollback = SqlError("secret")
        self.connection.commit.side_effect = initial
        self.connection.rollback.side_effect = rollback
        block = Mock()
        with self.assertRaises(DatabaseRollbackException) as error:
            asyncio.run(self.db.with_transaction(block))
        block.assert_called_once()
        self.assertIsInstance(block.call_args.args[0], DatabaseConnection)
        self.assertIs(error.exception.__cause__, initial)
        self.assertIs(error.exception.rollback_cause, rollback)
        self.assertNotIn("secret", str(error.exception))

    def test_only_suspending_sql_failures_retry_and_backoff_is_cancellable(self):
        self.db.connect(self.connector)
        block = Mock(side_effect=[SqlError(), SqlError(), 243])
        with patch("asyncio.sleep") as sleep:
            self.assertEqual(asyncio.run(self.db.with_transaction(block)), 243)
            self.assertEqual(sleep.await_args_list, [call(.01), call(.01)])
            sleep.side_effect = asyncio.CancelledError()
            cancelled = Mock(side_effect=SqlError)
            with self.assertRaises(asyncio.CancelledError):
                asyncio.run(self.db.with_transaction(cancelled))
            cancelled.assert_called_once()
        for cause, attempts in ((SqlError, 3), (ValueError, 1), (asyncio.CancelledError, 1)):
            fail = Mock(side_effect=cause)
            with self.assertRaises(cause):
                asyncio.run(self.db.with_transaction(fail))
            self.assertEqual(fail.call_count, attempts)
        blocking = Mock(side_effect=SqlError)
        with self.assertRaises(SqlError):
            self.db.with_transaction_blocking(blocking)
        blocking.assert_called_once()
        self.assertEqual(self.connection.rollback.call_count, 9)

    def test_failed_scoping_never_runs_a_save(self):
        self.db.connect(self.connector)
        save = Mock()
        for schema in ("", "a;select", "A", "a\n", "_a", "a" * 64):
            with self.assertRaises(ValueError):
                self.db.with_transaction_blocking(save, schema=schema)
        self.connection.cursor.assert_not_called()
        cursor = MagicMock()
        self.connection.cursor.return_value = cursor
        cursor.__enter__.return_value.fetchone.return_value = ("public",)
        self.connection.autocommit = True
        with self.assertLogs("api.db.jdbc.game_database", level="ERROR"):
            with self.assertRaisesRegex(RuntimeError, "autocommit"):
                asyncio.run(self.db.with_schema_transaction("main", save))
        save.assert_not_called()

    def test_shared_connection_serializes_game_thread_and_service_transactions(self):
        self.db.connect(self.connector)
        entered, release, waiting, second = Event(), Event(), Event(), Event()

        def hold(_):
            entered.set()
            self.assertTrue(release.wait(3))

        def run():
            waiting.set()
            asyncio.run(self.db.with_transaction(lambda _: second.set()))

        with ThreadPoolExecutor(2) as workers:
            one = workers.submit(self.db.with_transaction_blocking, hold)
            self.assertTrue(entered.wait(2))
            two = workers.submit(run)
            try:
                self.assertTrue(waiting.wait(2))
                self.assertFalse(second.wait(.05))
            finally:
                release.set()
            one.result()
            two.result()
        self.assertTrue(second.is_set())


def scalar(connection, sql, params=(), **options):
    with connection.prepare_statement(sql, params, **options) as cursor:
        return cursor.fetchone()[0]


@skipUnless(os.environ.get("PYTHON_RS_TEST_POSTGRES") == "1" and
            os.environ.get("PYTHON_RS_TEST_FLYWAY") == "1", "Optional Central Flyway integration")
class WorldSchemaTests(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(chdir(self.root))
        self.enterContext(patch.dict(os.environ))
        for key in ("OPENRUNE_JDBC_URL", "OPENRUNE_DB_USER", "OPENRUNE_DB_PASSWORD"):
            os.environ.pop(key, None)

    def world(self, name, mode):
        Path("game.yml").write_text(f"""name: {name}
game-port: 0
revision: 243
environment: test
world: 255
world-types: [{mode}]
central:
  same-instance: true
  postgres:
    embedded-pgdata-dir: {name}
""", encoding="utf-8")
        graph = GameServerModule.create_injector(None, PluginClasspathScan("api.cheat"))
        database = graph.get(Database)
        self.assertIs(database, graph.get(GameDatabase))
        owner = graph.get(EmbeddedSameInstancePostgres)
        self.addCleanup(owner.stop)
        owner.ensure_started(graph.get(ServerConfig))
        self.assertTrue(graph.get(DatabaseConfig).uses_embedded_postgres)
        return graph

    def test_injected_service_keeps_database_open_for_drain_and_migrates_on_restart(self):
        world = self.world("drain", "gridmaster")
        services = world.get(Set[Service])
        service, = services
        self.assertIsInstance(service, GameDatabaseService)
        self.assertIs(service, next(iter(world.get(Set[Service]))))
        database = world.get(Database)
        saved = []

        class LastSave(Service):
            async def startup(self):
                pass

            async def shutdown(self):
                def save(connection):
                    with connection.prepare_statement("CREATE TABLE final_save AS SELECT 243 AS value"):
                        pass
                await database.with_schema_transaction("gridmaster", save)
                saved.append(True)

        async def lifecycle():
            manager = ServiceManager.create({service, LastSave()})
            started = await manager.await_startup()
            if isinstance(started, ServiceManager.StartResult.Error):
                raise started.throwable
            manager.shutdown()
            self.assertIsInstance(await manager.await_shutdown(), ServiceManager.ShutdownResult.Clean)

        asyncio.run(lifecycle())
        self.assertEqual(saved, [True])
        with self.assertRaisesRegex(RuntimeError, "closed"):
            database.with_transaction_blocking(self.fail)
        world.get(EmbeddedSameInstancePostgres).stop()
        restarted = self.world("drain", "gridmaster")
        loaded = restarted.get(Database)
        loaded.connect(restarted.get(GameConnection))
        self.addCleanup(loaded.close)
        self.assertEqual(loaded.with_transaction_blocking(
            lambda c: scalar(c, "SELECT value FROM final_save"), schema="gridmaster"), 243)

    def test_real_migrations_schema_scope_rollbacks_and_isolation(self):
        first, other = self.world("first", "gridmaster"), self.world("second", "main")
        db, peer = first.get(Database), other.get(Database)
        self.assertIsNot(db, peer)
        for world in (first, other):
            database = world.get(Database)
            database.connect(world.get(GameConnection))
            self.addCleanup(database.close)

        def query(conn):
            return scalar(conn, "SELECT current_schema()")

        self.assertEqual(asyncio.run(db.with_schema_transaction("gridmaster", query)), "gridmaster")
        self.assertEqual(db.with_transaction_blocking(query, schema="main"), "main")
        self.assertEqual(asyncio.run(db.with_transaction(query)), "public")
        with self.assertLogs("api.db.jdbc.game_database", level="ERROR"):
            with self.assertRaisesRegex(RuntimeError, "gridmaster"):
                peer.with_transaction_blocking(self.fail, schema="gridmaster")
        self.assertEqual(peer.with_transaction_blocking(query), "public")

        def history(conn):
            return scalar(conn, "SELECT count(*) FROM flyway_schema_history WHERE success AND type='SQL'")

        self.assertEqual(db.with_transaction_blocking(history), 23)
        for mode in ("main", "gridmaster"):
            self.assertEqual(db.with_transaction_blocking(history, schema=mode), 1)

        for view in ("progress_all", "stats_all"):
            def read_view(conn):
                return scalar(conn, "SELECT pg_get_viewdef(%s::regclass)", (view,))

            self.assertIn("gridmaster", db.with_transaction_blocking(read_view))
            self.assertNotIn("gridmaster", peer.with_transaction_blocking(read_view))

        def create(conn):
            with conn.prepare_statement("CREATE TABLE probe(id serial PRIMARY KEY, value integer)"):
                pass

        def insert(conn):
            return scalar(conn, "INSERT INTO probe(value) VALUES (%s)", (243,), auto_generated_keys=True)

        def abort(conn):
            insert(conn)
            raise ValueError("cancel save")

        for mode in ("main", "gridmaster"):
            db.with_transaction_blocking(create, schema=mode)
        self.assertEqual(asyncio.run(db.with_schema_transaction("gridmaster", insert)), 1)
        with self.assertRaisesRegex(ValueError, "cancel save"):
            asyncio.run(db.with_schema_transaction("main", abort))

        def count(conn):
            return scalar(conn, "SELECT count(*) FROM probe")

        self.assertEqual(db.with_transaction_blocking(count, schema="main"), 0)
        self.assertEqual(db.with_transaction_blocking(count, schema="gridmaster"), 1)
        self.assertEqual(db.with_transaction_blocking(query), "public")
