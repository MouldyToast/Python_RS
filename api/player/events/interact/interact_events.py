from api.player.protect.protected_access import ProtectedAccess
from engine.events.event import SuspendEvent


class ApEvent(SuspendEvent[ProtectedAccess]):
    def __init__(self, id: int):
        self.id = id


class OpEvent(SuspendEvent[ProtectedAccess]):
    def __init__(self, id: int):
        self.id = id


class ApDefaultEvent(ApEvent):
    ID = -1

    def __init__(self):
        super().__init__(self.ID)


class OpDefaultEvent(OpEvent):
    ID = -1

    def __init__(self):
        super().__init__(self.ID)
