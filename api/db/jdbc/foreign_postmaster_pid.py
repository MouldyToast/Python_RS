"""A copied PostgreSQL lock names the directory it was originally written for."""
import os
from pathlib import Path


class ForeignPostmasterPid:
    @staticmethod
    def _normalise(path):
        path = path.replace("\\", "/").rstrip("/")
        return path.lower() if os.name == "nt" else path

    @classmethod
    def clear_if_foreign(cls, data_dir: Path) -> str | None:
        pid_file = data_dir / "postmaster.pid"
        if not pid_file.is_file():
            return None
        with pid_file.open(encoding="utf-8") as stream:
            stream.readline()
            recorded = stream.readline().strip()
        if not recorded or cls._normalise(recorded) == cls._normalise(os.path.abspath(data_dir)):
            return None
        pid_file.unlink(missing_ok=True)
        return recorded
