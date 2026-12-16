from api.player.hook.ground_item_hooks import PlayerObjTakeValidator, PlayerObjTakeValidateHook


class PlayerModule:
    @staticmethod
    def bind(bindings):
        bindings.new_set_binding(PlayerObjTakeValidateHook)
        bindings.bind(PlayerObjTakeValidator, PlayerObjTakeValidator)
