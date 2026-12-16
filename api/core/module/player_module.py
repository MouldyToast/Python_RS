from api.player.hook.ground_item_hooks import PlayerObjTakeValidator, PlayerObjTakeValidateHook
from api.player.protect.protected_access_launcher import ProtectedAccessLauncher
from engine.game.entity.player_list import PlayerList
from engine.game.entity.util.shuffled_player_list import ShuffledPlayerList


class PlayerModule:
    @staticmethod
    def bind(bindings):
        bindings.new_set_binding(PlayerObjTakeValidateHook)
        bindings.bind(ProtectedAccessLauncher, ProtectedAccessLauncher)
        bindings.bind(PlayerObjTakeValidator, PlayerObjTakeValidator)
        bindings.bind(ShuffledPlayerList, _shuffled_player_list_provider)


def _shuffled_player_list_provider(player_list: PlayerList) -> ShuffledPlayerList:
    return ShuffledPlayerList(player_list)
