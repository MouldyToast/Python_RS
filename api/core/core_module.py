from api.account.account_module import AccountModule
from api.area_checker.area_checker_module import AreaCheckerModule
from api.core.module.entity_hit_module import EntityHitModule
from api.core.module.game_map_module import GameMapModule
from api.core.module.player_module import PlayerModule
from api.core.module.registry_module import RegistryModule
from api.random.random_module import RandomModule
from api.route.route_module import RouteModule


class CoreModule:
    @staticmethod
    def bind(bindings):
        AccountModule.bind(bindings)
        AreaCheckerModule.bind(bindings)
        EntityHitModule.bind(bindings)
        GameMapModule.bind(bindings)
        PlayerModule.bind(bindings)
        RandomModule.bind(bindings)
        RegistryModule.bind(bindings)
        RouteModule.bind(bindings)
