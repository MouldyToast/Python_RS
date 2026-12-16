from api.realm_config.realm_config_loader import RealmConfigLoader
from api.realm_config.realm_config_service import RealmConfigService
from engine.plugin.module.plugin_module import PluginModule
from server.services.service import Service


class RealmConfigModule(PluginModule):
    def bind(self, bindings):
        bindings.bind(RealmConfigLoader, RealmConfigLoader)
        bindings.add_set_binding(Service, RealmConfigService)
