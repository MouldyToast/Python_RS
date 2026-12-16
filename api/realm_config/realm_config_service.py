import logging

from api.db.database import Database
from api.realm.realm import Realm
from api.realm_config.realm_config_loader import RealmConfigLoader
from api.server_config.server_config import ServerConfig
from central_common.sql.open_rune_sql import OpenRuneSql
from engine.game.world.world_type import WorldType
from server.services.listener_service import ListenerService


logger = logging.getLogger(__name__)


class RealmConfigService(ListenerService):
    def __init__(self, realm: Realm, server_config: ServerConfig, loader: RealmConfigLoader,
                 database: Database):
        self._realm = realm
        self._server_config = server_config
        self._loader = loader
        self._database = database

    async def signal_startup(self):
        world_id = self._server_config.world
        config = await self._loader.load(world_id)
        if config is None:
            raise RuntimeError(f"World not found in database: world_id={world_id}")
        self._realm.update_config(config)
        await self._clear_ghost_online_sessions(world_id)
        logger.info("Loaded world %s configuration: %s", world_id, config)

    async def _clear_ghost_online_sessions(self, game_world_id):
        sql = OpenRuneSql.text("game/character/characters_clear_online_presence_on_world.sql", ("?", "%s"))

        def clear(connection):
            with connection.prepare_statement(sql, (game_world_id,)):
                pass

        for mode in WorldType.supported_from(self._server_config.world_types):
            try:
                await self._database.with_schema_transaction(mode.key, clear)
            except Exception:
                logger.warning("Could not clear online-session markers for world type %r",
                               mode.key, exc_info=True)

    async def signal_shutdown(self):
        pass

    async def startup(self):
        pass

    async def shutdown(self):
        pass
