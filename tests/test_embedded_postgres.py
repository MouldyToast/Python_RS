"""Use disposable, independent PGDATA roots. Never read a developer's game.yml."""
from contextlib import chdir
from dataclasses import replace
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase, skipUnless
from unittest.mock import patch

from api.db.jdbc.embedded_same_instance_postgres import EmbeddedSameInstancePostgres
from api.server_config.server_config import CentralPostgresYaml, OpenRuneCentralGameConfig, ServerConfig
from api.server_config.server_config_loader import ServerConfigLoader
from central_common.db.embedded.embedded_postgres_support import EmbeddedPostgresSupport
from engine.module.injector import Injector


def config(directory):
    pg = CentralPostgresYaml(embedded_pgdata_dir=str(directory))
    central = OpenRuneCentralGameConfig(same_instance=True, postgres=pg)
    return ServerConfig("probe", 0, 243, "test", 255, central=central)


def connect(triple):
    import psycopg

    url, user, password = triple
    return psycopg.connect(url.removeprefix("jdbc:"), user=user, password=password, connect_timeout=2)


class PostgresConfigTests(TestCase):
    def test_default_disabled_and_external_servers_never_touch_pgdata(self):
        self.enterContext(chdir(self.enterContext(TemporaryDirectory())))
        self.enterContext(patch.dict(sys.modules, pixeltable_pgserver=None, psycopg=None, psutil=None))
        owner = EmbeddedSameInstancePostgres()
        default = ServerConfigLoader().create_default()
        external = CentralPostgresYaml(jdbc_url="jdbc:postgresql://localhost/external",
                                       embedded_pgdata_dir="pgdata")
        for settings in (
            default,
            replace(default, central=OpenRuneCentralGameConfig()),
            replace(default, central=OpenRuneCentralGameConfig(same_instance=True)),
            replace(default, central=OpenRuneCentralGameConfig(same_instance=True, postgres=external)),
        ):
            owner.ensure_started(settings)
            self.assertIsNone(owner.jdbc_triple_if_embedded())
            self.assertEqual(list(Path.cwd().iterdir()), [])


@skipUnless(os.environ.get("PYTHON_RS_TEST_POSTGRES") == "1", "Optional PostgreSQL integration tests")
class EmbeddedPostgresTests(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.directory = self.root / "test world"
        self.settings = config(self.directory)
        self.owner = self.world()

    def world(self):
        injector = Injector()
        instance = injector.get(EmbeddedSameInstancePostgres)
        self.assertIs(instance, injector.get(EmbeddedSameInstancePostgres))
        self.addCleanup(instance.stop)
        return instance

    def test_boot_reuse_separate_world_and_restart_preserve_committed_data(self):
        self.owner.ensure_started(self.settings)
        triple = self.owner.jdbc_triple_if_embedded()
        self.owner.ensure_started(self.settings)
        self.assertEqual(triple, self.owner.jdbc_triple_if_embedded())
        with connect(triple) as connection:
            connection.execute("CREATE TABLE probe(id integer)")
            connection.execute("INSERT INTO probe VALUES (243)")
        other = self.world()
        other.ensure_started(config(self.root / "independent"))
        self.assertNotEqual(triple, other.jdbc_triple_if_embedded())
        reused = self.world()
        reused.ensure_started(self.settings)
        self.assertEqual(reused.jdbc_triple_if_embedded(), triple)
        reused.stop()
        self.assertFalse((self.directory / "postmaster.pid").exists())
        self.owner.stop()
        self.owner.stop()
        self.assertIsNone(self.owner.jdbc_triple_if_embedded())
        with connect(other.jdbc_triple_if_embedded()) as connection:
            self.assertIsNone(connection.execute("SELECT to_regclass('probe')").fetchone()[0])
        self.owner.ensure_started(self.settings)
        with connect(self.owner.jdbc_triple_if_embedded()) as connection:
            self.assertEqual(connection.execute("SELECT id FROM probe").fetchone(), (243,))

    def test_force_stop_uses_the_last_directory_and_allows_recovery(self):
        self.owner.ensure_started(self.settings)
        self.owner.force_stop_now()
        self.assertFalse((self.directory / "postmaster.pid").exists())
        self.assertIsNone(self.owner.jdbc_triple_if_embedded())
        self.owner.ensure_started(self.settings)
        with connect(self.owner.jdbc_triple_if_embedded()) as connection:
            self.assertEqual(connection.execute("SELECT 1").fetchone(), (1,))

    def test_timeout_retains_directory_for_watchdog(self):
        entered, done = Event(), Event()
        self.owner.ensure_started(self.settings)

        def stall(*_):
            entered.set()
            done.wait(3)

        original = EmbeddedPostgresSupport.force_stop
        try:
            with (patch.object(EmbeddedPostgresSupport, "stop_postmaster", side_effect=stall),
                  patch.object(EmbeddedPostgresSupport, "force_stop") as force):
                self.owner.stop(timeout_ms=30)
                self.assertTrue(entered.wait(1))
                force.assert_called_once_with(self.directory)
                self.owner.force_stop_now()
                self.assertEqual(force.call_count, 2)
        finally:
            original(self.directory)
            done.set()

    def test_shutdown_hook_can_query_before_bootstrap_stops_postgres(self):
        # The child interpreter exits with an active cluster. Its last query
        # runs in an exit hook installed before starting the database.
        probe = """
import atexit, sys
from tests.test_embedded_postgres import config, connect, EmbeddedSameInstancePostgres
owner = EmbeddedSameInstancePostgres()
@atexit.register
def close():
    try:
        with connect(owner.jdbc_triple_if_embedded()) as db:
            print('query at shutdown', db.execute('SELECT 1').fetchone()[0])
    finally:
        owner.stop()
        print('stopped')
owner.ensure_started(config(sys.argv[1]))
"""
        try:
            result = subprocess.run([sys.executable, "-c", probe, str(self.directory)],
                                    capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("query at shutdown 1\nstopped", result.stdout, result.stderr)
            self.assertFalse((self.directory / "postmaster.pid").exists())
        finally:
            EmbeddedPostgresSupport.ensure_stopped(self.directory)

    def test_stale_lock_is_removed_and_foreign_process_is_never_stopped(self):
        self.directory.mkdir()
        pid = self.directory / "postmaster.pid"
        pid.write_text(f"12345678\n{self.directory}\n0\n9999\n")
        with patch("psutil.pid_exists", return_value=False):
            plan = EmbeddedPostgresSupport.plan_start(self.directory)
        self.assertIsInstance(plan, EmbeddedPostgresSupport.StartPlan.StartNew)
        self.assertFalse(pid.exists())
        pid.write_text(f"{os.getpid()}\n{self.directory}\n0\n9999\n")
        with self.assertRaisesRegex(RuntimeError, "outside the embedded cluster"):
            EmbeddedPostgresSupport.force_stop(self.directory)
        self.assertTrue(pid.exists())

    def test_only_bind_failures_retry_once(self):
        from pixeltable_pgserver.pgexec import pgexec

        starts = []

        def bind_failure(command, args, *a, **kw):
            if command == "pg_ctl" and "start" in args:
                starts.append(command)
                if len(starts) == 1:
                    (self.directory / "startup.log").write_text("could not bind IPv4 address")
                    raise subprocess.CalledProcessError(1, command)
            return pgexec(command, args, *a, **kw)

        with patch("pixeltable_pgserver.pgexec.pgexec", side_effect=bind_failure):
            self.owner.ensure_started(self.settings)
        self.assertEqual(len(starts), 2)
        with connect(self.owner.jdbc_triple_if_embedded()) as connection:
            self.assertEqual(connection.execute("SELECT 1").fetchone(), (1,))

    def test_hung_control_command_rechecks_cluster_before_stopping_workers(self):
        self.directory.mkdir()
        pid = self.directory / "postmaster.pid"
        pid.write_text(f"12345678\n{self.directory}\n0\n59342\n")
        with (patch("psutil.pid_exists", return_value=True),
              patch("psutil.Process") as process,
              patch("psutil.wait_procs", return_value=([], [])),
              patch("pixeltable_pgserver.pgexec.pgexec", side_effect=subprocess.TimeoutExpired("pg_ctl", 10)),
              patch("socket.create_connection", side_effect=ConnectionRefusedError)):
            root = process.return_value
            root.name.return_value = "postgres"
            root.cmdline.return_value = ["postgres", "-D", str(self.directory)]
            child = root.children.return_value[0]
            root.children.return_value = [child]
            EmbeddedPostgresSupport.force_stop(self.directory)
            child.kill.assert_called_once_with()
            root.kill.assert_called_once_with()
        self.assertFalse(pid.exists())
