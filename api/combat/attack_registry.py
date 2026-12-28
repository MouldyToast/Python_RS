"""
attack_registry.py — spell obj id -> attack implementation + weapon
obj id -> weapon attack implementation (Merge 3 of the combat file
consolidation; formerly api/spells/spell_attack_registry.py +
api/weapons/weapon_registry.py, Phases 4a/4c of the magic port).

Spell side mirrors OpenRune api/spells/attack/{SpellAttack,
SpellAttackRegistry, SpellAttackRepository}.kt. The registry is empty
at boot; content plugins (elemental_spells.py, Phase 5) register their
SpellAttack implementations at plugin startup, mirroring OpenRune's
SpellAttackMap -> SpellAttackScript flow.

Weapon side mirrors OpenRune api/weapons/{Weapon, WeaponRegistry,
WeaponRepository}.kt. Parallel to the spell registry but for weapons
with custom combat behavior — most immediately powered staves
(CombatAttack.Staff -> MagicWeapon: Trident, Tumeken's Shadow, etc.),
with MeleeWeapon and RangedWeapon slots for special weapons. Empty at
boot; populated by content plugins (powered_staves.py, Phase 5).

Adaptation notes vs the Kotlin sources:
  - No ProtectedAccess coroutines: `attack(session, target, attack)`
    is a plain method taking the session. PvN only for now — `target`
    is an NPC; the Player-target overload lands with PvP support.
  - Spell keys are int obj ids (OpenRune internal-name strings resolve
    through obj.sym before registration).
  - Weapon attack() returns the R6 continue/stop bool for our swing
    loop (OpenRune returns whether the weapon handled the attack; our
    loop folds "handled + continue" into one value — see Weapon.attack
    doc).
  - WeaponRegistry get_* take a worn-slot tuple (id, count) or a
    plain int id.
  - registerByContent (content-group registration) is omitted — no
    content-group data exists in rsprox-py yet.

Attached to server.spell_attack_registry / server.weapon_registry
during boot, before script startup.
"""

__all__ = [
    "MagicWeapon",
    "MeleeWeapon",
    "RangedWeapon",
    "SpellAttack",
    "SpellAttackRegistry",
    "SpellAttackRepository",
    "Weapon",
    "WeaponRegistry",
    "WeaponRepository",
]


# ===========================================================================
# Spell attack registry (formerly api/spells/spell_attack_registry.py)
# ===========================================================================

class SpellAttack:
    """Base class for spell attack implementations (OpenRune interface
    SpellAttack). Subclasses override attack()."""

    def attack(self, session, target, attack):
        """Execute this spell's attack against `target` with the resolved
        CombatAttack.Spell `attack`. Returns the swing loop's R6
        continue/stop bool (True = continue combat)."""
        raise NotImplementedError


class SpellAttackRegistry:
    class Result:
        class Add:
            Success = "Success"
            AlreadyAdded = "AlreadyAdded"

    def __init__(self):
        self._attacks = {}  # {spell obj id: SpellAttack}

    def get(self, spell_obj_id):
        return self._attacks.get(spell_obj_id)

    def contains(self, spell_obj_id):
        return spell_obj_id in self._attacks

    def spell_ids(self):
        return set(self._attacks.keys())

    def add(self, spell_obj_id, attack):
        if spell_obj_id in self._attacks:
            return self.Result.Add.AlreadyAdded
        self._attacks[spell_obj_id] = attack
        return self.Result.Add.Success


class SpellAttackRepository:
    """Registration front-end with hard-error duplicate semantics
    (OpenRune SpellAttackRepository.assertValidResult)."""

    def __init__(self, registry):
        self.registry = registry

    def register(self, spell_obj_id, attack):
        result = self.registry.add(spell_obj_id, attack)
        if result == SpellAttackRegistry.Result.Add.AlreadyAdded:
            raise RuntimeError(f"Spell already mapped: {spell_obj_id}")


# ===========================================================================
# Weapon registry (formerly api/weapons/weapon_registry.py)
# ===========================================================================

class Weapon:
    """Base weapon attack implementation. Subclass one of the typed
    markers (MeleeWeapon / RangedWeapon / MagicWeapon), not this."""

    def attack(self, session, target, attack):
        """Execute this weapon's attack. To cancel the combat
        interaction call WeaponAttackManager.stop_combat explicitly;
        returning True continues combat (R6), False stops it."""
        raise NotImplementedError


class MeleeWeapon(Weapon):
    """Handles CombatAttack.Melee."""


class RangedWeapon(Weapon):
    """Handles CombatAttack.Ranged."""


class MagicWeapon(Weapon):
    """Handles CombatAttack.Staff (powered staves)."""

    owns_attack_delay = False
    attack_range = None


def _obj_id(obj):
    if obj is None:
        return None
    return obj[0] if isinstance(obj, tuple) else obj


class WeaponRegistry:
    class Result:
        class Add:
            Success = "Success"
            AlreadyAdded = "AlreadyAdded"

    def __init__(self):
        self._weapons = {}  # {weapon obj id: Weapon}

    def _get(self, obj):
        return self._weapons.get(_obj_id(obj))

    def get_melee(self, obj):
        weapon = self._get(obj)
        return weapon if isinstance(weapon, MeleeWeapon) else None

    def get_ranged(self, obj):
        weapon = self._get(obj)
        return weapon if isinstance(weapon, RangedWeapon) else None

    def get_magic(self, obj):
        weapon = self._get(obj)
        return weapon if isinstance(weapon, MagicWeapon) else None

    def add(self, obj_id, weapon):
        if obj_id in self._weapons:
            return self.Result.Add.AlreadyAdded
        self._weapons[obj_id] = weapon
        return self.Result.Add.Success

    def remove(self, obj_id):
        self._weapons.pop(obj_id, None)


class WeaponRepository:
    """Registration front-end with hard-error duplicate semantics
    (OpenRune WeaponRepository). register() takes an obj sym name
    resolved through entity_defs, or a plain int id."""

    def __init__(self, registry, entity_defs=None):
        self.registry = registry
        self.entity_defs = entity_defs

    def register(self, obj, weapon):
        obj_id = self._resolve(obj)
        result = self.registry.add(obj_id, weapon)
        if result == WeaponRegistry.Result.Add.AlreadyAdded:
            raise RuntimeError(f"Weapon already mapped: {obj}")

    def replace(self, obj, weapon):
        obj_id = self._resolve(obj)
        self.registry.remove(obj_id)
        self.registry.add(obj_id, weapon)

    def _resolve(self, obj):
        if isinstance(obj, int):
            return obj
        if self.entity_defs is None:
            raise RuntimeError(f"entity_defs required to resolve sym: {obj}")
        d = self.entity_defs.objs_by_sym.get(obj)
        if d is None:
            raise RuntimeError(f"No item mapped: {obj}")
        return d.id
