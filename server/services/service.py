from abc import ABC, abstractmethod


class Service(ABC):
    """Application-thread lifecycle, including shutdown after failed startup."""

    @abstractmethod
    async def startup(self) -> None: ...

    @abstractmethod
    async def shutdown(self) -> None: ...
