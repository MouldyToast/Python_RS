from abc import ABC, abstractmethod
from typing import Generic, TypeVar


T = TypeVar("T")


class JacksonCodec(ABC, Generic[T]):
    def __init__(self, value_type: type[T]):
        self.type = value_type

    @abstractmethod
    def serialize(self, value: T): ...

    @abstractmethod
    def deserialize(self, value) -> T: ...
