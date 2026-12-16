"""Central's same-directory PostgreSQL reuse and cleanup boundary."""
from dataclasses import dataclass
from pathlib import Path
import re
import socket
import subprocess
import time


@dataclass(frozen=True)
class Session:
    jdbc_url: str
    port: int
    data_dir: Path
    user: str = "postgres"
    password: str = ""


class EmbeddedPostgresSupport:
    class StartPlan:
        @dataclass(frozen=True)
        class Reuse:
            session: Session

        @dataclass(frozen=True)
        class StartNew:
            pass

    @staticmethod
    def jdbc_url_for_port(port):
        return f"jdbc:postgresql://127.0.0.1:{port}/postgres"

    @staticmethod
    def _configured_port(directory):
        path = directory / "postgresql.conf"
        if path.is_file():
            for line in path.read_text(encoding="utf-8").splitlines():
                match = re.fullmatch(r"\s*port\s*=\s*(\d+)\s*(?:#.*)?", line)
                if match:
                    return int(match[1])
        return None

    @classmethod
    def _postmaster(cls, directory):
        path = directory / "postmaster.pid"
        if not path.is_file():
            return None
        lines = path.read_text(encoding="utf-8").splitlines()
        if len(lines) < 4 or not lines[0].strip().isdigit():
            path.unlink(missing_ok=True)
            return None
        pid = int(lines[0])
        import psutil

        if not psutil.pid_exists(pid):
            path.unlink(missing_ok=True)
            return None
        if Path(lines[1].strip()).resolve() != directory:
            return None
        port = lines[3].strip()
        port = int(port) if port.isdigit() else cls._configured_port(directory)
        if port is None:
            return None
        return pid, port

    @classmethod
    def plan_start(cls, data_dir):
        directory = data_dir.resolve()
        info = cls._postmaster(directory)
        if info is None:
            return cls.StartPlan.StartNew()
        import psycopg

        _, port = info
        url = cls.jdbc_url_for_port(port)
        try:
            with psycopg.connect(url.removeprefix("jdbc:"), user="postgres", password="",
                                 connect_timeout=2) as connection:
                actual, = connection.execute("SHOW data_directory").fetchone()
                if Path(actual).resolve() != directory:
                    raise RuntimeError("PostgreSQL serves another data directory")
        except psycopg.Error:
            cls.force_stop(directory)
            return cls.StartPlan.StartNew()
        return cls.StartPlan.Reuse(Session(url, port, directory))

    @classmethod
    def ensure_stopped(cls, data_dir):
        if cls._postmaster(data_dir) is not None:
            cls.force_stop(data_dir)

    @classmethod
    def force_stop(cls, data_dir):
        directory = data_dir.resolve()
        info = cls._postmaster(directory)
        if info is not None:
            _, port = info
            cls.stop_postmaster(directory, "immediate")
        else:
            port = cls._configured_port(directory)
        if port:
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=.2):
                        pass
                except OSError:
                    break
                time.sleep(.05)

    @classmethod
    def stop_postmaster(cls, data_dir, mode):
        """Use PostgreSQL's own control command, scoped to the verified cluster."""
        directory = data_dir.resolve()
        info = cls._postmaster(directory)
        if info is None:
            return
        import psutil
        from pixeltable_pgserver.pgexec import pgexec
        from pixeltable_pgserver.utils import POSTGRES_VERSIONS, cmdline_names_data_dir

        pid, _ = info
        try:
            process = psutil.Process(pid)
            if (process.name().lower() not in ("postgres", "postgres.exe", "postmaster")
                    or not cmdline_names_data_dir(process.cmdline(), directory)):
                raise RuntimeError("Refusing to stop a process outside the embedded cluster")
            try:
                pgexec("pg_ctl", ["-D", str(directory), "stop", "-m", mode, "-w", "-t", "8"],
                       POSTGRES_VERSIONS[16], timeout=10)
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
                if cls._postmaster(directory) != info:
                    return
                if mode != "immediate":
                    raise
                # A stuck postmaster cannot process pg_ctl's request. Recheck
                # process identity before terminating its remaining workers.
                if not process.is_running() or not cmdline_names_data_dir(process.cmdline(), directory):
                    raise
                workers = process.children(recursive=True)
                for child in workers:
                    try:
                        child.kill()
                    except psutil.NoSuchProcess:
                        pass
                process.kill()
                _, remaining = psutil.wait_procs([process, *workers], timeout=8)
                if any(p.status() != psutil.STATUS_ZOMBIE for p in remaining):
                    raise TimeoutError("Embedded PostgreSQL workers failed to exit")
                if cls._postmaster(directory) == info:
                    (directory / "postmaster.pid").unlink(missing_ok=True)
        except psutil.NoSuchProcess:
            if cls._postmaster(directory) == info:
                raise
