from engine.events.event import UnboundEvent


class GameLifecycle:
    class Startup(UnboundEvent):
        __slots__ = ()

    class StartCycle(UnboundEvent):
        __slots__ = ()

    class LateCycle(UnboundEvent):
        __slots__ = ()

    class EndCycle(UnboundEvent):
        __slots__ = ()

    class Shutdown(UnboundEvent):
        __slots__ = ()

    class UpdateInfo(UnboundEvent):
        __slots__ = ()
