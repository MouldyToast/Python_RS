from dataclasses import dataclass

from api.player.hook.player_loc_op_hook import PlayerLocOpHook
from api.player.hook.player_post_tick_hook import PlayerPostTickHook
from api.player.hook.ground_item_hooks import PlayerObjTakeValidator, PlayerObjTakeValidateHook
from api.player.protect.protected_access_launcher import ProtectedAccessLauncher
from engine.game.entity.player_list import PlayerList
from engine.game.entity.util.shuffled_player_list import ShuffledPlayerList
from engine.module.injector import Provider, inject


class PlayerModule:
    @staticmethod
    def bind(bindings):
        bindings.new_set_binding(PlayerPostTickHook)
        bindings.new_set_binding(PlayerObjTakeValidateHook)
        bindings.new_set_binding(PlayerLocOpHook)
        bindings.bind(ProtectedAccessLauncher, ProtectedAccessLauncher)
        bindings.bind(PlayerObjTakeValidator, PlayerObjTakeValidator)
        bindings.bind_provider(ShuffledPlayerList, ShuffledPlayerListProvider)


@inject
@dataclass(frozen=True, slots=True)
class ShuffledPlayerListProvider(Provider[ShuffledPlayerList]):
    player_list: PlayerList

    def get(self) -> ShuffledPlayerList:
        return ShuffledPlayerList(self.player_list)
