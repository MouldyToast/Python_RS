"""One application graph per world. Resolve constructors only after all modules bind."""
from collections.abc import Set
from dataclasses import dataclass
from functools import partial
from inspect import Parameter, signature
from threading import RLock
from typing import Annotated, Callable, Generic, Protocol, TypeVar, get_args, get_origin, get_type_hints


T = TypeVar("T", covariant=True)


class Provider(Protocol[T]):
    def get(self) -> T: ...


@dataclass(frozen=True, slots=True)
class _BoundProvider(Generic[T]):
    get: Callable[[], T]


@dataclass(frozen=True, slots=True)
class _Binding:
    factory: Callable
    singleton: bool
    provider: bool = False


def inject(cls):
    """Allow unscoped constructor injection unless a module binds a specific lifetime."""
    cls.__inject__ = True
    return cls


def singleton(cls):
    """Scope an injectable implementation itself, including direct resolution."""
    cls.__singleton__ = True
    return inject(cls)


def _provider_target(key):
    qualifiers = ()
    if get_origin(key) is Annotated:
        key, *qualifiers = get_args(key)
    if get_origin(key) is not Provider:
        return None
    target, = get_args(key)
    return Annotated[target, *qualifiers] if qualifiers else target


def _dependencies(factory):
    required = []
    for param in signature(factory).parameters.values():
        if param.default is not Parameter.empty or param.kind in (Parameter.VAR_POSITIONAL, Parameter.VAR_KEYWORD):
            continue
        if param.kind is Parameter.POSITIONAL_ONLY:
            raise TypeError(f"Cannot inject positional-only parameter {factory}.{param.name}")
        required.append(param.name)
    if not required:
        return {}
    constructor = factory.__init__ if isinstance(factory, type) else factory
    hints = get_type_hints(constructor, include_extras=True)
    for name in required:
        if name not in hints:
            raise TypeError(f"Missing dependency annotation for {factory}.{name}")
    return {name: hints[name] for name in required}


class Injector:
    def __init__(self):
        self._links = {}
        self._bindings = {}
        self._instances = {}
        self._sets = {}
        self._set_instances = {}
        self._contributions = set()
        self._resolution_lock = RLock()
        self._resolving = []

    def _check(self, key):
        if key in self._links or key in self._bindings or key in self._instances or key in self._sets:
            raise ValueError(f"Duplicate binding for {key}")

    def bind_instance(self, key, instance):
        self._check(key)
        self._instances[key] = instance

    def bind(self, key, factory, *, singleton=True):
        self._check(key)
        self._bindings[key] = _Binding(factory, singleton)

    def bind_provider(self, key, provider, *, singleton=True):
        """Scope the result independently of the provider's own lifetime."""
        self._check(key)
        self._bindings[key] = _Binding(provider, singleton, provider=True)

    def bind_base_and_impl(self, base, implementation):
        if base == implementation:
            raise ValueError("Base and implementation must be distinct bindings")
        self._check(base)
        self.bind(implementation, implementation)
        self._links[base] = implementation

    def new_set_binding(self, key):
        if Set[key] not in self._sets:
            self._check(Set[key])
            self._sets[Set[key]] = {}

    def add_set_binding(self, key, implementation, *, singleton=True):
        self.new_set_binding(key)
        if Set[key] in self._set_instances:
            raise ValueError(f"Already resolved contributions for {key}")
        members = self._sets[Set[key]]
        if implementation in members:
            raise ValueError(f"Duplicate contribution to {key}: {implementation}")
        # A contribution scopes one link in one set. Direct requests keep
        # the implementation's own scope, even when another set also uses it.
        self._contributions.add(implementation)
        members[implementation] = singleton

    def construct(self, factory):
        return factory(**{name: self.get(dep) for name, dep in _dependencies(factory).items()})

    def _binding(self, key):
        if key in self._bindings:
            return self._bindings[key]
        if isinstance(key, type) and (getattr(key, "__inject__", False) or key in self._contributions):
            return _Binding(key, singleton=bool(vars(key).get("__singleton__")))
        raise LookupError(f"Missing binding for {key}")

    def validate(self):
        """Check all declared bindings after module installation, before startup."""
        self._validate_graph([*self._bindings, *self._sets])

    def _validate_graph(self, roots):
        # A provider starts a separate construction path. Check it after the
        # current path so it cannot hide an eager cycle through the same key.
        checked = set()

        def visit(key, path):
            key = self._links.get(key, key)
            if key in checked or key in self._instances:
                return
            if key in path:
                raise ValueError(f"Circular binding: {path} -> {key}")
            target = _provider_target(key)
            if target is not None:
                roots.append(target)
            elif key in self._sets:
                for member in self._sets[key]:
                    visit(member, (*path, key))
            else:
                binding = self._binding(key)
                if binding.provider:
                    visit(binding.factory, (*path, key))
                else:
                    for dep in _dependencies(binding.factory).values():
                        visit(dep, (*path, key))
            checked.add(key)

        while roots:
            visit(roots.pop(), ())

    def get(self, key):
        # Lazy providers can be called by different scheduled service threads.
        # Construction is recursive, so the lock belongs to this injector.
        with self._resolution_lock:
            return self._resolve(key)

    def _resolve(self, key):
        key = self._links.get(key, key)
        if key in self._instances:
            return self._instances[key]
        target = _provider_target(key)
        if target is not None:
            self._validate_graph([target])
            return _BoundProvider(partial(self.get, target))
        if key in self._resolving:
            raise ValueError(f"Circular binding: {self._resolving} -> {key}")
        self._resolving.append(key)
        try:
            if key in self._sets:
                return self._resolve_set(key)
            binding = self._binding(key)
            if binding.provider:
                value = self.get(binding.factory).get()
            else:
                value = self.construct(binding.factory)
            if binding.singleton:
                self._instances[key] = value
            return value
        finally:
            self._resolving.pop()

    def _resolve_set(self, key):
        scoped = self._set_instances.setdefault(key, {})
        members = {}
        for cls, singleton in self._sets[key].items():
            if cls in scoped:
                member = scoped[cls]
            else:
                member = self.get(cls)
                if singleton:
                    scoped[cls] = member
            if member is None or member in members:
                raise ValueError(f"Null or duplicate contribution to {key} from {cls}")
            members[member] = None
        return members.keys()
