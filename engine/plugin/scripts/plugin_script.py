from abc import ABC, abstractmethod

from engine.module.injector import inject
from engine.plugin.scripts.script_context import ScriptContext


@inject
class PluginScript(ABC):
    world_types = ()
    world_type_deny_message = None

    @abstractmethod
    def startup(self, context: ScriptContext):
        """Register this script's handlers in its world."""

    def shutdown(self, context: ScriptContext):
        """External scripts can release resources before unloading."""
