from api.db.database_config import DatabaseConfig
from engine.module.injector import Provider


class GameConnection:
    def __init__(self, config_provider: Provider[DatabaseConfig]):
        self._config_provider = config_provider

    def connect(self):
        config = self._config_provider.get()
        if not config.jdbc_url.startswith("jdbc:postgresql:"):
            raise ValueError("Expected a PostgreSQL JDBC URL")
        import psycopg

        return psycopg.connect(
            config.jdbc_url.removeprefix("jdbc:"),
            user=config.user,
            password=config.password,
            autocommit=False,
        )
