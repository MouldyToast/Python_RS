from engine.plugin.module.plugin_module import PluginModule
from content.raids.toa.party.toa_party_manager import ToaPartyManager


class ToaPartyModule(PluginModule):
    def bind(self, bindings):
        bindings.bind(ToaPartyManager, ToaPartyManager)
