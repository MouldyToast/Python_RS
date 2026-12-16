from dataclasses import dataclass, field
import os

from api.db.jdbc.embedded_same_instance_postgres import EmbeddedSameInstancePostgres
from api.server_config.server_config import ServerConfig


_STOCK_GAME_JDBC_127 = "jdbc:postgresql://127.0.0.1:5432/openrune_game"
_STOCK_GAME_JDBC_LOCALHOST = "jdbc:postgresql://localhost:5432/openrune_game"


@dataclass(frozen=True, slots=True)
class DatabaseConfig:
    jdbc_url: str = field(repr=False)
    user: str
    password: str = field(repr=False)
    uses_embedded_postgres: bool

    @classmethod
    def create(cls, server_config: ServerConfig, postgres: EmbeddedSameInstancePostgres):
        embedded = postgres.jdbc_triple_if_embedded()
        game = server_config.database.postgres if server_config.database else None
        game_url = game.jdbc_url.strip() if game else ""
        stock = game_url.lower() in (_STOCK_GAME_JDBC_127, _STOCK_GAME_JDBC_LOCALHOST)
        if embedded is not None and (not game_url or stock):
            return cls._from_base(embedded, True)

        central = server_config.central.postgres if server_config.central else None
        pg = game if game_url else central
        if pg and pg.jdbc_url.strip():
            base = (pg.jdbc_url.strip(), pg.user.strip() or "openrune", pg.password)
        else:
            base = (_STOCK_GAME_JDBC_127, "openrune", "openrune")
        return cls._from_base(base, False)

    @classmethod
    def _from_base(cls, base, uses_embedded_postgres):
        url, user, password = base
        override = os.getenv("OPENRUNE_JDBC_URL", "").strip()
        override_password = os.getenv("OPENRUNE_DB_PASSWORD")
        return cls(
            override or url,
            os.getenv("OPENRUNE_DB_USER", "").strip() or user,
            password if override_password is None else override_password.strip(),
            uses_embedded_postgres and not override,
        )
