import asyncio
from contextlib import suppress
import logging
import re
from threading import RLock

from api.db.database import Database, T, Transaction
from api.db.database_config import DatabaseConfig
from api.db.database_connection import DatabaseConnection
from api.db.jdbc.game_connection import GameConnection
from api.db.util.database_rollback_exception import DatabaseRollbackException
from api.server_config.server_config import ServerConfig
from central_common.db.flyway_migrator import FlywayMigrator
from engine.game.world.world_type import WorldType
from engine.module.injector import Provider


logger = logging.getLogger(__name__)


class GameDatabase(Database):
    MAX_ATTEMPTS = 3
    BACKOFF_MILLIS = 10
    SCHEMA_NAME_PATTERN = re.compile(r"[a-z][a-z0-9_]{0,62}")

    def __init__(self, config_provider: Provider[DatabaseConfig],
                 server_config_provider: Provider[ServerConfig]):
        self._config_provider = config_provider
        self._server_config_provider = server_config_provider
        self._transaction_lock = RLock()
        self._connection = None

    def connect(self, connector: GameConnection):
        with self._transaction_lock:
            if self._connection is not None:
                raise RuntimeError("Connection already initialized.")
            config = self._config_provider.get()
            connection = connector.connect()
            try:
                FlywayMigrator.migrate(config.jdbc_url, config.user, config.password)
                self._migrate_world_type_schemas(config)
                connection.commit()
            except BaseException:
                with suppress(Exception):
                    connection.rollback()
                with suppress(Exception):
                    connection.close()
                raise
            self._connection = connection

    def close(self):
        with self._transaction_lock:
            self._assert_valid_connection()
            self._connection.close()

    def _migrate_world_type_schemas(self, config):
        served = WorldType.supported_from(self._server_config_provider.get().world_types)
        FlywayMigrator.migrate_world_types(
            config.jdbc_url, config.user, config.password, [mode.key for mode in served],
        )

    async def with_transaction(self, block: Transaction[T]) -> T:
        return await self.with_schema_transaction(None, block)

    async def with_schema_transaction(self, schema: str | None, block: Transaction[T]) -> T:
        self._assert_valid_connection()
        from psycopg import Error

        for _ in range(self.MAX_ATTEMPTS - 1):
            try:
                return self.with_transaction_blocking(block, schema=schema)
            except Error:
                await asyncio.sleep(self.BACKOFF_MILLIS / 1000)
        return self.with_transaction_blocking(block, schema=schema)

    def with_transaction_blocking(self, block: Transaction[T], *, schema: str | None = None) -> T:
        with self._transaction_lock:
            self._assert_valid_connection()
            connection = self._connection
            try:
                self._apply_schema_search_path(connection, schema)
                result = block(DatabaseConnection(connection))
                connection.commit()
                return result
            except BaseException as cause:
                try:
                    connection.rollback()
                except BaseException as rollback:
                    raise DatabaseRollbackException(cause, rollback) from cause
                raise

    def _apply_schema_search_path(self, connection, schema):
        if schema is None:
            return
        if not self.SCHEMA_NAME_PATTERN.fullmatch(schema):
            raise ValueError(f"Not a valid schema identifier: '{schema}'")
        with connection.cursor() as statement:
            statement.execute(f'SET LOCAL search_path TO "{schema}", public')
        self._verify_schema_search_path(connection, schema)

    @staticmethod
    def _verify_schema_search_path(connection, schema):
        with connection.cursor() as statement:
            statement.execute("SELECT current_schema()")
            row = statement.fetchone()
        effective = row[0] if row else None
        if effective == schema:
            return
        reason = ("connection is in autocommit mode, so SET LOCAL did not stick"
                  if connection.autocommit else f"schema '{schema}' does not exist or is inaccessible")
        logger.error("Schema scoping failed for %r, effective schema %r (%s)", schema, effective, reason)
        raise RuntimeError(f"Could not scope transaction to schema '{schema}': {reason}")

    def _assert_valid_connection(self):
        if self._connection is None:
            raise RuntimeError("Connection was not initialized.")
        if self._connection.closed:
            raise RuntimeError("Connection is closed.")
