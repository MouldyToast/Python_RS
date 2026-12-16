"""The bootstrap owns PostgreSQL until every service has finished shutdown."""
import logging
from pathlib import Path
import socket
import subprocess
from threading import RLock, Thread

from api.db.jdbc.foreign_postmaster_pid import ForeignPostmasterPid
from api.server_config.server_config import ServerConfig
from central_common.db.embedded.embedded_postgres_support import EmbeddedPostgresSupport, Session
from engine.module.injector import singleton


logger = logging.getLogger(__name__)


@singleton
class EmbeddedSameInstancePostgres:
    DEFAULT_STOP_TIMEOUT_MS = 5000

    def __init__(self):
        self._lock = RLock()
        self._embedded = None
        self._reused = None
        self._active_data_dir = None
        self._last_known_data_dir = None

    def ensure_started(self, config: ServerConfig):
        central = config.central
        if central is None or not central.same_instance:
            return
        pg = central.postgres
        if pg is None or pg.jdbc_url.strip():
            return
        with self._lock:
            if self._embedded or self._reused:
                return
            directory = Path(pg.embedded_pgdata_dir.strip() or ".data/postgres").resolve()
            directory.mkdir(mode=0o700, parents=True, exist_ok=True)
            self._active_data_dir = self._last_known_data_dir = directory
            other = ForeignPostmasterPid.clear_if_foreign(directory)
            if other:
                logger.warning("Removed a copied PostgreSQL lock from %s in %s", other, directory)
            plan = EmbeddedPostgresSupport.plan_start(directory)
            if isinstance(plan, EmbeddedPostgresSupport.StartPlan.Reuse):
                self._reused = plan.session
            else:
                self._embedded = self._start_new_embedded(directory)

    def jdbc_triple_if_embedded(self):
        with self._lock:
            session = self._embedded or self._reused
            if session is not None:
                return session.jdbc_url, session.user, session.password
            return None

    def stop(self, timeout_ms=DEFAULT_STOP_TIMEOUT_MS):
        with self._lock:
            owned, directory = self._embedded, self._active_data_dir
            self._embedded = self._reused = self._active_data_dir = None
        if directory is None:
            return

        def close():
            try:
                if owned:
                    EmbeddedPostgresSupport.stop_postmaster(directory, "fast")
            except Exception:
                logger.exception("Normal PostgreSQL shutdown failed")
            finally:
                try:
                    EmbeddedPostgresSupport.ensure_stopped(directory)
                except Exception:
                    logger.exception("Could not stop embedded PostgreSQL in %s", directory)

        worker = Thread(target=close, name="embedded-pg-stop", daemon=True)
        worker.start()
        worker.join(timeout_ms / 1000)
        if worker.is_alive():
            self._force_stop(directory)

    def force_stop_now(self):
        with self._lock:
            self._embedded = self._reused = self._active_data_dir = None
            directory = self._last_known_data_dir
        if directory is not None:
            self._force_stop(directory)

    @staticmethod
    def _force_stop(directory):
        try:
            EmbeddedPostgresSupport.force_stop(directory)
        except Exception:
            logger.exception("Could not force-stop PostgreSQL in %s", directory)

    @staticmethod
    def _start_new_embedded(directory):
        # Use the bundled binaries directly. A package-level exit hook could
        # stop the database before the account saving service drains.
        from pixeltable_pgserver.pgexec import pgexec
        from pixeltable_pgserver.utils import POSTGRES_VERSIONS

        binaries = POSTGRES_VERSIONS[16]

        if not (directory / "PG_VERSION").is_file():
            pgexec("initdb", ["-D", str(directory), "--no-locale", "--encoding=UTF8",
                              "--auth=trust", "--username=postgres"], binaries, timeout=30)
        log = directory / "startup.log"
        for attempt in range(2):
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            offset = log.stat().st_size if log.exists() else 0
            try:
                options = f"-h 127.0.0.1 -p {port} -c unix_socket_directories="
                pgexec("pg_ctl", ["-D", str(directory), "start", "-w", "-t", "30",
                                  "-l", str(log), "-o", options], binaries, timeout=32)
            except subprocess.CalledProcessError:
                if attempt or not log.exists():
                    raise
                with log.open("rb") as stream:
                    stream.seek(offset)
                    if b"could not bind" not in stream.read().lower():
                        raise
                EmbeddedPostgresSupport.force_stop(directory)
            else:
                return Session(EmbeddedPostgresSupport.jdbc_url_for_port(port), port, directory)
