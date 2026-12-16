"""Compatibility adapter for handlers still using the legacy payment sequence."""

from abc import abstractmethod

from api.combat.combat_weapon.special_attack_registry import CombatPlugin


class LegacySpecialPlugin(CombatPlugin):
    @property
    @abstractmethod
    def name(self):
        """Concrete plugins declare name as a class attribute."""

    accepts = None
    hooks = None

    def startup(self, bus, server):
        server.special_attack_registry.register_legacy(
            self.name, self.attack, self.accepts, self.hooks)
