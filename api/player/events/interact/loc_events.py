# OpenRune-Server: api/player/src/main/kotlin/org/rsmod/api/player/events/interact/LocEvents.kt
"""Typed scenery operations and approaches. The base and visible loc remain distinct."""
from api.player.events.interact.interact_events import ApEvent, OpDefaultEvent, OpEvent
from engine.game.loc.bound_loc_info import BoundLocInfo
from or_cache.types.object_server_type import ObjectServerType


class LocEvents:
    class Op(OpEvent):
        def __init__(self, loc: BoundLocInfo, vis: BoundLocInfo, type: ObjectServerType):
            super().__init__(type.id)
            self.loc = loc
            self.vis = vis
            self.type = type

    class Op1(Op):
        pass

    class Op2(Op):
        pass

    class Op3(Op):
        pass

    class Op4(Op):
        pass

    class Op5(Op):
        pass

    class Ap(ApEvent):
        def __init__(self, loc: BoundLocInfo, vis: BoundLocInfo, type: ObjectServerType):
            super().__init__(type.id)
            self.loc = loc
            self.vis = vis
            self.type = type

    class Ap1(Ap):
        pass

    class Ap2(Ap):
        pass

    class Ap3(Ap):
        pass

    class Ap4(Ap):
        pass

    class Ap5(Ap):
        pass


class LocContentEvents:
    class Op(OpEvent):
        def __init__(self, loc: BoundLocInfo, vis: BoundLocInfo, type: ObjectServerType, content: int):
            super().__init__(content)
            self.loc = loc
            self.vis = vis
            self.type = type

    class Op1(Op):
        pass

    class Op2(Op):
        pass

    class Op3(Op):
        pass

    class Op4(Op):
        pass

    class Op5(Op):
        pass

    class Ap(ApEvent):
        def __init__(self, loc: BoundLocInfo, vis: BoundLocInfo, type: ObjectServerType, content: int):
            super().__init__(content)
            self.loc = loc
            self.vis = vis
            self.type = type

    class Ap1(Ap):
        pass

    class Ap2(Ap):
        pass

    class Ap3(Ap):
        pass

    class Ap4(Ap):
        pass

    class Ap5(Ap):
        pass


class LocCategoryEvents:
    class Op(OpEvent):
        def __init__(self, loc: BoundLocInfo, vis: BoundLocInfo, type: ObjectServerType, category: int | None = None):
            super().__init__(type.category if category is None else category)
            self.loc = loc
            self.vis = vis
            self.type = type

    class Op1(Op):
        pass

    class Op2(Op):
        pass

    class Op3(Op):
        pass

    class Op4(Op):
        pass

    class Op5(Op):
        pass

    class Ap(ApEvent):
        def __init__(self, loc: BoundLocInfo, vis: BoundLocInfo, type: ObjectServerType, category: int | None = None):
            super().__init__(type.category if category is None else category)
            self.loc = loc
            self.vis = vis
            self.type = type

    class Ap1(Ap):
        pass

    class Ap2(Ap):
        pass

    class Ap3(Ap):
        pass

    class Ap4(Ap):
        pass

    class Ap5(Ap):
        pass


class LocDefaultEvents:
    class Op(OpDefaultEvent):
        def __init__(self, loc: BoundLocInfo, vis: BoundLocInfo, type: ObjectServerType):
            super().__init__()
            self.loc = loc
            self.vis = vis
            self.type = type

    class Op1(Op):
        pass

    class Op2(Op):
        pass

    class Op3(Op):
        pass

    class Op4(Op):
        pass

    class Op5(Op):
        pass

    class Ap(ApEvent):
        def __init__(self, loc: BoundLocInfo, vis: BoundLocInfo, type: ObjectServerType):
            super().__init__(type.id)
            self.loc = loc
            self.vis = vis
            self.type = type

    class Ap1(Ap):
        pass

    class Ap2(Ap):
        pass

    class Ap3(Ap):
        pass

    class Ap4(Ap):
        pass

    class Ap5(Ap):
        pass


class LocUnimplementedEvents:
    class Op(OpEvent):
        def __init__(self, loc: BoundLocInfo, vis: BoundLocInfo, type: ObjectServerType):
            super().__init__(type.id)
            self.loc = loc
            self.vis = vis
            self.type = type

    class Op1(Op):
        pass

    class Op2(Op):
        pass

    class Op3(Op):
        pass

    class Op4(Op):
        pass

    class Op5(Op):
        pass
