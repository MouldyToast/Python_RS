from api.core.module.entity_hit_module import EntityHitModule
from api.core.module.player_module import PlayerModule
from api.random.random_module import RandomModule


class CoreModule:
    @staticmethod
    def bind(bindings):
        EntityHitModule.bind(bindings)
        PlayerModule.bind(bindings)
        RandomModule.bind(bindings)
