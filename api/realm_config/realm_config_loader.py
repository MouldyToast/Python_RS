from typing import Annotated

from api.db.database import Database
from api.db.database_connection import DatabaseConnection
from api.parsers.jackson.object_mapper import ObjectMapper
from api.parsers.json.json import Json
from api.realm.realm import RealmConfig
from central_common.sql.open_rune_sql import OpenRuneSql
from engine.map.coord_grid import CoordGrid


class RealmConfigLoader:
    def __init__(self, database: Database, object_mapper: Annotated[ObjectMapper, Json]):
        self._database = database
        self._object_mapper = object_mapper

    async def load(self, world_id: int) -> RealmConfig | None:
        return await self._database.with_transaction(lambda conn: self._load_world(conn, world_id))

    def _load_world(self, connection: DatabaseConnection, world_id: int):
        sql = OpenRuneSql.text("game/realm/select_config_by_world_id.sql", ("?", "%s"))
        with connection.prepare_statement(sql, (world_id,)) as statement:
            row = statement.fetchone()
            if row is None:
                return None
            data = dict(zip((column.name for column in statement.description), row, strict=True))
        broadcast = data["login_broadcast"]
        return RealmConfig(
            id=data["realm_id"],
            login_message=data["login_message"],
            login_broadcast=broadcast if broadcast and broadcast.strip() else None,
            base_xp_rate=data["player_xp_rate_in_hundreds"] / 100.0,
            global_xp_rate=data["global_xp_rate_in_hundreds"] / 100.0,
            spawn_coord=self._to_coord_grid(data["spawn_coord"]),
            respawn_coord=self._to_coord_grid(data["respawn_coord"]),
            dev_mode=bool(data["dev_mode"]),
            require_registration=bool(data["require_registration"]),
            auto_assign_display_names=bool(data["auto_assign_display_names"]),
        )

    def _to_coord_grid(self, value: str):
        return self._object_mapper.read_value(f'"{value}"', CoordGrid)
