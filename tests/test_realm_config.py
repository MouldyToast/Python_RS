import asyncio
from collections.abc import Set
from contextlib import chdir
from dataclasses import replace
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import AsyncMock, Mock, patch

from api.db.database import Database
from api.db.database_config import DatabaseConfig
from api.db.jdbc.embedded_same_instance_postgres import EmbeddedSameInstancePostgres
from api.db.jdbc.game_connection import GameConnection
from api.db.jdbc.game_database_service import GameDatabaseService
from api.realm.realm import Realm, RealmConfig
from api.realm_config.realm_config_loader import RealmConfigLoader
from api.realm_config.realm_config_service import RealmConfigService
from api.server_config.server_config import ServerConfig
from engine.map.coord_grid import CoordGrid
from engine.plugin.scan.plugin_classpath_scan import PluginClasspathScan
from server.app.game_server_module import GameServerModule
from server.services.service import Service
from server.services.service_manager import ServiceManager


class RealmConfigTests(TestCase):
    def setUp(self):
        self.enterContext(chdir(self.enterContext(TemporaryDirectory())))
        self.scan = PluginClasspathScan("api.realm_config")

    def graph(self):
        return GameServerModule.create_injector(None, self.scan)

    def test_discovered_listener_and_realm_are_world_local(self):
        first, second = self.graph(), self.graph()
        realm = first.get(Realm)
        self.assertEqual(realm.name, "255")
        self.assertIs(first.get(Realm), realm)
        self.assertIsNot(second.get(Realm), realm)
        self.assertIs(first.get(RealmConfigLoader), first.get(RealmConfigLoader))
        self.assertIsNot(first.get(RealmConfigLoader), second.get(RealmConfigLoader))
        services = first.get(Set[Service])
        self.assertEqual(list(map(type, services)), [GameDatabaseService, RealmConfigService])
        with self.assertRaisesRegex(RuntimeError, "not been initialized"):
            _ = realm.config
        config = RealmConfig(5, None, None, 1, 1, CoordGrid.ZERO, CoordGrid.ZERO, False, True, False)
        realm.update_config(config)
        self.assertIs(realm.config, config)
        realm.update_config(replace(config, id=6))
        self.assertEqual(realm.config.id, 6)
        with self.assertRaisesRegex(RuntimeError, "not been initialized"):
            _ = second.get(Realm).config

    def test_failed_cleanup_of_one_mode_does_not_skip_another(self):
        world = self.graph()
        realm = world.get(Realm)
        config = replace(world.get(ServerConfig), world_types=("main", "gridmaster", "main"))
        loader = Mock(spec=RealmConfigLoader)
        modes = []

        async def clean(mode, clear):
            self.assertIs(realm.config, loader.load.return_value)
            modes.append(mode)
            if mode == "main":
                raise RuntimeError("unavailable")

        database = AsyncMock(spec=Database)
        database.with_schema_transaction.side_effect = clean
        listener = RealmConfigService(realm, config, loader, database)
        with (patch("api.realm_config.realm_config_service.OpenRuneSql.text"),
              self.assertLogs("api.realm_config.realm_config_service", level="WARNING")):
            asyncio.run(listener.signal_startup())
        self.assertEqual(modes, ["main", "gridmaster"])

    @skipUnless(os.environ.get("PYTHON_RS_TEST_POSTGRES") == "1" and
                os.environ.get("PYTHON_RS_TEST_FLYWAY") == "1", "Optional Central Flyway integration")
    def test_missing_world_rolls_back_then_registered_world_clears_only_its_own_sessions(self):
        self.enterContext(patch.dict(os.environ))
        for name in ("OPENRUNE_JDBC_URL", "OPENRUNE_DB_USER", "OPENRUNE_DB_PASSWORD"):
            os.environ.pop(name, None)
        Path("game.yml").write_text("""name: Test
game-port: 0
revision: 243
environment: test
world: 255
world-types: [gridmaster]
central:
  same-instance: true
  postgres:
    embedded-pgdata-dir: realm
""", encoding="utf-8")

        def start_world():
            world = self.graph()
            manager = ServiceManager.create(world.get(Set[Service]))
            owner = world.get(EmbeddedSameInstancePostgres)
            self.addCleanup(owner.stop)
            owner.ensure_started(world.get(ServerConfig))
            self.assertTrue(world.get(DatabaseConfig).uses_embedded_postgres)
            return world, manager

        failed, manager = start_world()
        result = asyncio.run(manager.await_startup())
        self.assertIsInstance(result, ServiceManager.StartResult.Clean)
        self.assertIn("world_id=255", str(result.throwable))
        with self.assertRaisesRegex(RuntimeError, "closed"):
            failed.get(Database).with_transaction_blocking(self.fail)
        with self.assertRaisesRegex(RuntimeError, "not been initialized"):
            _ = failed.get(Realm).config

        with failed.get(GameConnection).connect() as connection:
            connection.execute("""INSERT INTO realms
                (realm_id, name, login_message, login_broadcast, player_xp_rate_in_hundreds,
                 global_xp_rate_in_hundreds, spawn_coord, respawn_coord, dev_mode)
                VALUES (8, 'test', 'hello', '  ', 125, 200, '0_50_50_21_18', '2_50_51_0_63', 1)""")
            connection.execute("INSERT INTO worlds(world_id, host, activity, realm_id) VALUES (255, 'local', '', 8)")
            connection.execute("INSERT INTO accounts(id, account_name, password_hash) VALUES (1, 'sample', '')")
            connection.execute("INSERT INTO account_characters(id, account_id) VALUES (1, 1), (2, 1)")
            for schema in ("main", "gridmaster"):
                connection.execute(f"""INSERT INTO {schema}.character_progress
                    (character_id, online_central_world_id, online_session_heartbeat)
                    VALUES (1, 255, now()), (2, 256, now())""")
        failed.get(EmbeddedSameInstancePostgres).stop()

        async def lifecycle():
            world, manager = start_world()
            result = await manager.await_startup()
            if isinstance(result, ServiceManager.StartResult.Error):
                raise result.throwable
            try:
                self.assertEqual(world.get(Realm).config, RealmConfig(
                    8, "hello", None, 1.25, 2.0, CoordGrid.from_coords(3221, 3218),
                    CoordGrid.from_coords(3200, 3327, 2), True, True, False,
                ))
                with world.get(GameConnection).connect() as connection:
                    for schema in ("main", "gridmaster"):
                        rows = connection.execute(f"""SELECT online_central_world_id,
                            online_session_heartbeat IS NOT NULL FROM {schema}.character_progress
                            ORDER BY character_id""").fetchall()
                        expected = (255, True) if schema == "main" else (None, False)
                        self.assertEqual(rows, [expected, (256, True)])
            finally:
                manager.shutdown()
                self.assertIsInstance(await manager.await_shutdown(), ServiceManager.ShutdownResult.Clean)

        asyncio.run(lifecycle())
