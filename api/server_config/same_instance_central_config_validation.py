from pathlib import Path

from api.server_config.server_config import ServerConfig


class SameInstanceCentralConfigValidation:
    @staticmethod
    def validate_after_load(config_file: Path, config: ServerConfig):
        central = config.central
        if central and central.same_instance and central.postgres is None:
            raise ValueError(SameInstanceCentralConfigValidation.missing_postgres_message(config_file))

    @staticmethod
    def missing_postgres_message(config_file: Path | None = None):
        location = f" ({config_file.resolve()})" if config_file else ""
        return (f"Invalid game.yml{location}\n"
                "Enabling central.same-instance requires a central.postgres block. "
                "Include pool-size even for embedded PostgreSQL.")
