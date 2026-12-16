from contextlib import chdir
from dataclasses import replace
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch

from api.db.database_config import DatabaseConfig
from api.db.jdbc.embedded_same_instance_postgres import EmbeddedSameInstancePostgres
from api.db.jdbc.game_connection import GameConnection
from api.db.jdbc.game_database_module import DatabaseConfigProvider
from api.server_config.server_config import (
    CentralPostgresYaml, GameDatabaseYaml, OpenRuneCentralGameConfig, PostgresDbYaml, ServerConfig,
)
from engine.module.injector import Provider
from engine.plugin.scan.plugin_classpath_scan import PluginClasspathScan
from server.app.game_server_module import GameServerModule


STOCK = "jdbc:postgresql://127.0.0.1:5432/openrune_game"
CUSTOM = "jdbc:postgresql://db:5432/custom"
EMBEDDED = ("jdbc:postgresql://127.0.0.1:45678/postgres", "postgres", "")


class GameConnectionTests(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(chdir(self.root))
        self.enterContext(patch.dict(os.environ))
        for name in ("OPENRUNE_JDBC_URL", "OPENRUNE_DB_USER", "OPENRUNE_DB_PASSWORD"):
            os.environ.pop(name, None)
        self.scan = PluginClasspathScan("api.cheat")

    def graph(self):
        return GameServerModule.create_injector(None, self.scan)

    def test_lazy_connection_and_provider_scope_without_optional_packages(self):
        self.enterContext(patch.dict(sys.modules, psycopg=None, pixeltable_pgserver=None, psutil=None))
        first, second = self.graph(), self.graph()
        connector = first.get(GameConnection)
        configs = first.get(Provider[DatabaseConfig])
        self.assertFalse(Path("game.yml").exists())
        self.assertIs(connector, first.get(GameConnection))
        self.assertIsNot(connector, second.get(GameConnection))
        provider = first.get(DatabaseConfigProvider)
        self.assertIs(provider, first.get(DatabaseConfigProvider))
        self.assertIs(provider.server_config, first.get(ServerConfig))
        self.assertIs(provider.postgres, first.get(EmbeddedSameInstancePostgres))
        self.assertIsNot(provider.postgres, second.get(EmbeddedSameInstancePostgres))
        original = configs.get()
        self.assertEqual(original, DatabaseConfig(STOCK, "openrune", "openrune", False))
        self.assertIsNot(original, first.get(DatabaseConfig))
        with patch.object(provider.postgres, "jdbc_triple_if_embedded", return_value=EMBEDDED):
            self.assertEqual(configs.get(), DatabaseConfig(*EMBEDDED, True))
            self.assertEqual(second.get(DatabaseConfig), original)
        self.assertEqual(configs.get(), original)
        self.assertEqual(list(self.root.iterdir()), [self.root / "game.yml"])

    def test_stock_urls_only_defer_to_running_embedded_database(self):
        owner = Mock(spec=EmbeddedSameInstancePostgres)
        central = OpenRuneCentralGameConfig(postgres=CentralPostgresYaml(" " + CUSTOM, " admin ", " keep "))
        config = ServerConfig("test", 0, 243, "test", 255, central=central)
        for url in ("", "  ", STOCK, " JDBC:POSTGRESQL://LOCALHOST:5432/OPENRUNE_GAME "):
            with self.subTest(url=url):
                game = GameDatabaseYaml(PostgresDbYaml(url, " ", " game "))
                settings = replace(config, database=game)
                owner.jdbc_triple_if_embedded.return_value = EMBEDDED
                self.assertEqual(DatabaseConfig.create(settings, owner), DatabaseConfig(*EMBEDDED, True))
                owner.jdbc_triple_if_embedded.return_value = None
                expected = (DatabaseConfig(url.strip(), "openrune", " game ", False) if url.strip()
                            else DatabaseConfig(CUSTOM, "admin", " keep ", False))
                self.assertEqual(DatabaseConfig.create(settings, owner), expected)
        self.assertEqual(DatabaseConfig.create(replace(config, central=None), owner),
                         DatabaseConfig(STOCK, "openrune", "openrune", False))
        owner.jdbc_triple_if_embedded.return_value = EMBEDDED
        for url in (CUSTOM, STOCK + "?sslmode=require"):
            game = GameDatabaseYaml(PostgresDbYaml(" " + url + " ", " guest ", ""))
            self.assertEqual(DatabaseConfig.create(replace(config, database=game), owner),
                             DatabaseConfig(url, "guest", "", False))

    def test_environment_precedence_is_rechecked_at_connect_and_secrets_are_hidden(self):
        graph = self.graph()
        owner = graph.get(EmbeddedSameInstancePostgres)
        driver = Mock()
        connector = graph.get(GameConnection)
        with (patch.object(owner, "jdbc_triple_if_embedded", return_value=EMBEDDED),
              patch.dict(sys.modules, psycopg=driver)):
            os.environ.update(OPENRUNE_JDBC_URL=" ", OPENRUNE_DB_PASSWORD=" secret ", OPENRUNE_DB_USER=" ")
            self.assertEqual(graph.get(DatabaseConfig), DatabaseConfig(EMBEDDED[0], "postgres", "secret", True))
            os.environ.update(OPENRUNE_JDBC_URL=" " + CUSTOM + "?password=secret ",
                              OPENRUNE_DB_USER=" new ", OPENRUNE_DB_PASSWORD=" ")
            config = graph.get(DatabaseConfig)
            self.assertFalse(config.uses_embedded_postgres)
            self.assertNotIn("secret", repr(config))
            self.assertIs(connector.connect(), driver.connect.return_value)
            driver.connect.assert_called_once_with("postgresql://db:5432/custom?password=secret",
                                                   user="new", password="", autocommit=False)
            os.environ["OPENRUNE_JDBC_URL"] = "jdbc:other:secret"
            with self.assertRaisesRegex(ValueError, "PostgreSQL"):
                connector.connect()
            driver.connect.assert_called_once()

    @skipUnless(os.environ.get("PYTHON_RS_TEST_POSTGRES") == "1", "Optional PostgreSQL integration")
    def test_connectors_created_before_startup_reach_independent_clusters(self):
        worlds = [self.graph(), self.graph()]
        connectors = [world.get(GameConnection) for world in worlds]
        for index, world in enumerate(worlds):
            owner = world.get(EmbeddedSameInstancePostgres)
            self.addCleanup(owner.stop)
            pg = CentralPostgresYaml(embedded_pgdata_dir=str(self.root / str(index)))
            central = OpenRuneCentralGameConfig(same_instance=True, postgres=pg)
            owner.ensure_started(replace(world.get(ServerConfig), central=central))
            self.assertTrue(world.get(DatabaseConfig).uses_embedded_postgres)
        with connectors[0].connect() as first, connectors[0].connect() as peer, connectors[1].connect() as other:
            self.assertFalse(first.autocommit)
            self.assertNotEqual(first.info.backend_pid, peer.info.backend_pid)
            self.assertNotEqual(first.info.port, other.info.port)
            first.execute("CREATE TABLE probe(id integer)")
            first.commit()
            first.execute("INSERT INTO probe VALUES (243)")
            self.assertEqual(peer.execute("SELECT count(*) FROM probe").fetchone(), (0,))
            first.commit()
            self.assertEqual(peer.execute("SELECT id FROM probe").fetchone(), (243,))
            self.assertEqual(other.execute("SELECT to_regclass('probe')").fetchone(), (None,))
