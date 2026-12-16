from engine.plugin.module.plugin_module import PluginModule


class PluginModuleLoader:
    @staticmethod
    def load(scan):
        return [cls() for cls in scan.implementations(PluginModule)
                if PluginModule in cls.__bases__]
