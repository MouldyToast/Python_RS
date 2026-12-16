from abc import abstractmethod

from server.services.service import Service


class ListenerService(Service):
    @abstractmethod
    async def signal_startup(self) -> None: ...

    @abstractmethod
    async def signal_shutdown(self) -> None: ...
