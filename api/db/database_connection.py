from contextlib import contextmanager


class DatabaseConnection:
    def __init__(self, connection):
        self._connection = connection

    @contextmanager
    def prepare_statement(self, sql: str, params=(), *, auto_generated_keys=False):
        """Bind Python DB-API parameters and scope the prepared cursor to the statement."""
        if auto_generated_keys:
            sql = sql.rstrip().removesuffix(";") + " RETURNING *"
        with self._connection.cursor() as cursor:
            cursor.execute(sql, params, prepare=True)
            yield cursor
