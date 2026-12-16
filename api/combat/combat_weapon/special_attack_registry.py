"""Server-owned combat registrations shared by the combat tab and swings."""

from abc import abstractmethod
from dataclasses import dataclass
from functools import cache
from types import SimpleNamespace
from typing import Callable, NamedTuple

from api.combat.combat_weapon.special_attack_types import CombatSpecial, SpecType
from api.parsers.special_attack_definitions import load_special_attack_definitions
from engine.events.event_bus import EventBus
from engine.module.injector import Injector
from engine.plugin.scripts.plugin_script import PluginScript
from server.shared.loader.plugin_script_loader import load_plugins


class ResolvedSpecial(NamedTuple):
    profile: SpecType
    energy: int
    method: CombatSpecial | None


@dataclass(frozen=True)
class WeaponHooks:
    """Optional stages supplied alongside a special, including its normal swing effects."""
    ranged_start: Callable | None = None
    projectile: Callable | None = None
    launch_sound: Callable | None = None
    ranged_impact: Callable | None = None
    extra_animation: Callable | None = None
    projected_defence: Callable | None = None
    splat_effect: Callable | None = None
    special_range: Callable | None = None
    target_graphic: Callable | None = None
    melee_damage: Callable | None = None
    strength_bonus: Callable | None = None


_NO_HOOKS = WeaponHooks()


@dataclass(frozen=True)
class WeaponEffects:
    """Passive equipment behaviour, independent of special activation."""
    staff_range: int | None = None
    category: str | None = None
    owns_special: bool = False
    accuracy_bonus: Callable | None = None
    damage_bonus: Callable | None = None
    staff_attribute: object | None = None
    spell_cast: Callable | None = None
    finish_cast: Callable | None = None
    spell_multiplier: Callable | None = None
    start_swing: Callable | None = None
    finish_swing: Callable | None = None
    charges: Callable | None = None
    finish_shot: Callable | None = None
    normalize: Callable | None = None
    ranged_impact: Callable | None = None
    incoming_damage: Callable | None = None
    offhand_special: Callable | None = None
    use_tile_distance: bool = False
    paired_hits: bool = False
    cap_to_hp: bool = False
    melee_strength: bool = False
    recheck_ammo: bool = False
    damage_ratio: tuple[int, int] = (1, 1)
    suppress_autocast: bool = False


_NO_EFFECTS = WeaponEffects()


class SpecialAttackRegistry:
    def __init__(self):
        definitions = load_special_attack_definitions()
        self.profiles = dict(definitions.profiles)
        self.by_item = {
            item: ResolvedSpecial(self.profiles[name], cost, None)
            for item, (name, cost) in definitions.weapons.items()
        }
        self.methods = {}
        self.legacy_handlers = {}
        self._hooks = {}
        self._effects = {}
        self.staff_modifiers = {}
        self.dispatch = None
        self.roll_bolt_effect = None

    def validate(self):
        if not callable(self.dispatch) or not callable(self.roll_bolt_effect):
            raise RuntimeError("Combat dispatcher or ammunition effects failed to load")

    def register(self, method: CombatSpecial, hooks=None):
        if method.id in self.methods or method.profile.name in self.profiles:
            raise ValueError(f"Duplicate special registration {method.id}")
        seen = set()
        for item in method.item_ids:
            if item in self.by_item or item in seen:
                raise ValueError(f"Duplicate special for item {item}")
            seen.add(item)
        if hooks:
            self.register_hooks(method.item_ids, hooks)
        self.methods[method.id] = method
        self.profiles[method.profile.name] = method.profile
        overrides = dict(method.energy_overrides)
        for item in method.item_ids:
            energy = overrides.get(item, method.energy_tenths)
            self.by_item[item] = ResolvedSpecial(method.profile, energy, method)

    def register_legacy(self, name, attack, accepts=None, hooks=None):
        if name not in load_special_attack_definitions().profiles or name in self.legacy_handlers:
            raise ValueError(f"Unknown or duplicate legacy special {name}")
        if hooks:
            self.register_hooks(self.item_ids(name), hooks)
        self.legacy_handlers[name] = (attack, accepts)

    def register_hooks(self, items, hooks):
        if self._hooks.keys() & set(items):
            raise ValueError(f"Duplicate weapon hooks for {items}")
        self._hooks.update(dict.fromkeys(items, hooks))

    def register_effects(self, items, effects):
        if self._effects.keys() & set(items):
            raise ValueError(f"Duplicate weapon effects for {items}")
        if effects.staff_attribute is not None and effects.damage_bonus:
            if effects.staff_attribute in self.staff_modifiers:
                raise ValueError(f"Duplicate staff modifier for {effects.staff_attribute}")
            self.staff_modifiers[effects.staff_attribute] = effects.damage_bonus
        self._effects.update(dict.fromkeys(items, effects))

    def effects(self, item):
        return self._effects.get(item, _NO_EFFECTS)

    def hooks(self, item):
        return self._hooks.get(item, _NO_HOOKS)

    def item_ids(self, name):
        return tuple(item for item, entry in self.by_item.items() if entry.profile.name == name)

    def has_special(self, item):
        return item in self.by_item or self.effects(item).owns_special

    def get_for_weapon_id(self, item):
        return self.by_item.get(item)


class CombatPlugin(PluginScript):
    """Combat definitions must load successfully before players can connect."""

    def __init__(self, registry: SpecialAttackRegistry):
        self.registry = registry


class WeaponEffectPlugin(CombatPlugin):
    items: tuple[int, ...]

    @property
    @abstractmethod
    def effects(self) -> WeaponEffects:
        """Concrete plugins declare effects as a class attribute."""

    def startup(self, context):
        self.registry.register_effects(self.items, self.effects)


class SpecialAttackPlugin(CombatPlugin):
    """Define a subclass beside the method. The normal content walk starts it."""
    @property
    @abstractmethod
    def special(self) -> CombatSpecial:
        """Concrete plugins declare special as a class attribute."""

    hooks = None

    def startup(self, context):
        self.registry.register(self.special, self.hooks)


@cache
def standalone_registry():
    """Tools without a game server use the same plugin discovery and startup."""
    registry = SpecialAttackRegistry()
    services = SimpleNamespace(special_attack_registry=registry)
    bus = EventBus()
    injector = Injector()
    injector.bind_instance(SpecialAttackRegistry, registry)
    load_plugins(("api", "content"), bus, services, plugin_type=CombatPlugin, injector=injector)
    registry.validate()
    return registry


def registry_for(owner):
    registry = getattr(owner, "special_attack_registry", None)
    return registry if isinstance(registry, SpecialAttackRegistry) else standalone_registry()


def get_for_weapon_id(obj_id):
    return standalone_registry().get_for_weapon_id(obj_id)


def get_spec_item_ids(name):
    return standalone_registry().item_ids(name)


def get_spec_type(name):
    return standalone_registry().profiles[name]


def get_spec(obj_id):
    entry = standalone_registry().get_for_weapon_id(obj_id)
    return (entry.profile, entry.energy) if entry else None


def get_special_animation_overrides(obj_id: int):
    return load_special_attack_definitions().animation_overrides.get(obj_id)


def equipped_effects(owner, session):
    from api.combat.combat_weapon.combat_equipment import WEARPOS_RIGHTHAND
    weapon = session.worn[WEARPOS_RIGHTHAND]
    return registry_for(owner).effects(weapon[0] if weapon else None)
