from api.player.protect.protected_access_launcher import ProtectedAccessLauncher
from api.player.hook.ground_item_hooks import PlayerObjTakeValidator, PlayerObjTakeValidateHook


class PlayerModule:
    @staticmethod
    def bind(bindings):
        bindings.new_set_binding(PlayerObjTakeValidateHook)
        bindings.bind(ProtectedAccessLauncher, ProtectedAccessLauncher)
        bindings.bind(PlayerObjTakeValidator, PlayerObjTakeValidator)
