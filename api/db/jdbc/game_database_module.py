from dataclasses import dataclass

from api.db.database import Database
from api.db.database_config import DatabaseConfig
from api.db.jdbc.embedded_same_instance_postgres import EmbeddedSameInstancePostgres
from api.db.jdbc.game_connection import GameConnection
from api.db.jdbc.game_database import GameDatabase
from api.db.jdbc.game_database_service import GameDatabaseService
from api.server_config.server_config import ServerConfig
from engine.module.injector import Provider, singleton
from server.services.service import Service


class GameDatabaseModule:
    @staticmethod
    def bind(bindings):
        bindings.bind_provider(DatabaseConfig, DatabaseConfigProvider, singleton=False)
        bindings.bind(GameConnection, GameConnection)
        bindings.bind_base_and_impl(Database, GameDatabase)
        bindings.add_set_binding(Service, GameDatabaseService)


@singleton
@dataclass(frozen=True, slots=True)
class DatabaseConfigProvider(Provider[DatabaseConfig]):
    server_config: ServerConfig
    postgres: EmbeddedSameInstancePostgres

    def get(self) -> DatabaseConfig:
        return DatabaseConfig.create(self.server_config, self.postgres)
