from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import TypeVar

from api.db.database_connection import DatabaseConnection


T = TypeVar("T")
Transaction = Callable[[DatabaseConnection], T]


class Database(ABC):
    @abstractmethod
    async def with_transaction(self, block: Transaction[T]) -> T: ...

    @abstractmethod
    async def with_schema_transaction(self, schema: str | None, block: Transaction[T]) -> T: ...
