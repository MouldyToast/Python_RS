from abc import ABC, abstractmethod


class PluginModule(ABC):
    @abstractmethod
    def bind(self, bindings):
        """Declare services and contributions before construction."""
