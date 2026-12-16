from abc import abstractmethod

from server.services.concurrent.scheduled_service import ScheduledService


class ScheduledListenerService(ScheduledService):
    """Receive signals on the same thread as setup and run."""

    @abstractmethod
    async def signal_startup(self) -> None: ...

    @abstractmethod
    async def signal_shutdown(self) -> None: ...
