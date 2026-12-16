from api.core.module.entity_hit_module import EntityHitModule
from api.core.module.player_module import PlayerModule
from api.core.module.realm_module import RealmModule
from api.db.database_module import DatabaseModule
from api.random.random_module import RandomModule
from api.server_config.server_config_module import ServerConfigModule


class CoreModule:
    @staticmethod
    def bind(bindings):
        DatabaseModule.bind(bindings)
        EntityHitModule.bind(bindings)
        PlayerModule.bind(bindings)
        RandomModule.bind(bindings)
        RealmModule.bind(bindings)
        ServerConfigModule.bind(bindings)
