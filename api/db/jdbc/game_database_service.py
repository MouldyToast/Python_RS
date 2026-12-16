import logging

from api.db.database_config import DatabaseConfig
from api.db.jdbc.game_connection import GameConnection
from api.db.jdbc.game_database import GameDatabase
from engine.module.injector import Provider, inject
from server.services.resource_service import ResourceService


logger = logging.getLogger(__name__)


@inject
class GameDatabaseService(ResourceService):
    def __init__(self, config_provider: Provider[DatabaseConfig], connector: GameConnection,
                 database: GameDatabase):
        self._config_provider = config_provider
        self._connector = connector
        self._database = database
        self._database_connected = False

    async def startup(self):
        self._connect_data_source()

    def _connect_data_source(self):
        self._database.connect(self._connector)
        self._database_connected = True

    async def shutdown(self):
        logger.info("Attempting to shut down game database service.")
        try:
            if self._database_connected:
                self._database.close()
            logger.info("Game database service successfully shut down.")
        except Exception:
            logger.exception("Game database service failed to shut down.")
