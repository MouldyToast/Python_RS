"""Compatibility adapter for handlers still using the legacy payment sequence."""

from api.combat.combat_weapon.special_attack_registry import CombatPlugin


class LegacySpecialPlugin(CombatPlugin):
    name = None
    accepts = None
    hooks = None

    def startup(self, bus, server):
        # Only concrete content modules provide a profile.
        if self.name is not None:
            server.special_attack_registry.register_legacy(
                self.name, self.attack, self.accepts, self.hooks)
