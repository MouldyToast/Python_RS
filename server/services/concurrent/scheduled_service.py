from abc import abstractmethod
from concurrent.futures import ThreadPoolExecutor

from server.services.service import Service


class ScheduledService(Service):
    """Setup and cooperative runs share one dedicated executor thread."""

    @abstractmethod
    def create_executor(self) -> ThreadPoolExecutor:
        """Return a new single-thread executor owned by the manager."""

    @abstractmethod
    async def setup(self) -> None: ...

    @abstractmethod
    async def run(self) -> None: ...
