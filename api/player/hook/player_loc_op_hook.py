from typing import Protocol

from api.player.player import Player
from api.player.protect.protected_access import ProtectedAccess
from engine.game.interact.interaction_op import InteractionOp
from engine.game.loc.bound_loc_info import BoundLocInfo


class PlayerLocOpHook(Protocol):
    def claims(self, player: Player, loc: BoundLocInfo, op: InteractionOp) -> bool: ...

    def op(self, access: ProtectedAccess, loc: BoundLocInfo, op: InteractionOp): ...
