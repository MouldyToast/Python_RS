from collections.abc import Set
from typing import Protocol


class PlayerObjTakeValidateHook(Protocol):
    def validate_take(self, player, obj, obj_type) -> str | None: ...


class PlayerObjTakeValidator:
    def __init__(self, hooks: Set[PlayerObjTakeValidateHook]):
        self.hooks = hooks

    def validate(self, player, obj, obj_type):
        for hook in self.hooks:
            denial = hook.validate_take(player, obj, obj_type)
            if denial is not None:
                return denial
        return None
