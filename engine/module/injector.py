"""One application graph per world. Resolve constructors only after all modules bind."""
from dataclasses import dataclass
from functools import partial
from inspect import Parameter, signature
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


def _provider_target(key):
    qualifiers = ()
    if get_origin(key) is Annotated:
        key, *qualifiers = get_args(key)
    if get_origin(key) is not Provider:
        return None
    target, = get_args(key)
    return Annotated[target, *qualifiers] if qualifiers else target


def _dependencies(factory):
    required = [p.name for p in signature(factory).parameters.values()
                if p.default is Parameter.empty and p.kind in
                (Parameter.POSITIONAL_OR_KEYWORD, Parameter.KEYWORD_ONLY)]
    if not required:
        return {}
    constructor = factory.__init__ if isinstance(factory, type) else factory
    hints = get_type_hints(constructor, include_extras=True)
    return {name: hints[name] for name in required}


class Injector:
    def __init__(self):
        self._links = {}
        self._bindings = {}
        self._instances = {}
        self._sets = {}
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
        if list[key] not in self._sets:
            self._check(list[key])
            self._sets[list[key]] = []

    def add_set_binding(self, key, implementation):
        self.new_set_binding(key)
        if list[key] in self._instances:
            raise ValueError(f"Already resolved contributions for {key}")
        members = self._sets[list[key]]
        if implementation in members:
            raise ValueError(f"Duplicate contribution to {key}: {implementation}")
        if (implementation not in self._bindings and implementation not in self._instances
                and implementation not in self._links):
            self.bind(implementation, implementation)
        members.append(implementation)

    def construct(self, factory):
        return factory(**{name: self.get(dep) for name, dep in _dependencies(factory).items()})

    def _binding(self, key):
        if key in self._bindings:
            return self._bindings[key]
        if isinstance(key, type) and vars(key).get("__inject__"):
            return _Binding(key, singleton=False)
        raise LookupError(f"Missing binding for {key}")

    def _validate(self, key, seen, path=()):
        """Check lazy constructor dependencies without constructing the target."""
        key = self._links.get(key, key)
        if key in path:
            raise ValueError(f"Circular binding: {path} -> {key}")
        if key in self._instances or key in seen:
            return
        seen.add(key)
        path = (*path, key)
        target = _provider_target(key)
        if target is not None:
            self._validate(target, seen)
        elif key in self._sets:
            for member in self._sets[key]:
                self._validate(member, seen, path)
        else:
            binding = self._binding(key)
            if binding.provider:
                self._validate(binding.factory, seen, path)
            else:
                for dep in _dependencies(binding.factory).values():
                    self._validate(dep, seen, path)

    def get(self, key):
        key = self._links.get(key, key)
        if key in self._instances:
            return self._instances[key]
        target = _provider_target(key)
        if target is not None:
            self._validate(target, set())
            return _BoundProvider(partial(self.get, target))
        if key in self._resolving:
            raise ValueError(f"Circular binding: {self._resolving} -> {key}")
        self._resolving.append(key)
        try:
            if key in self._sets:
                value = [self.get(cls) for cls in self._sets[key]]
            else:
                binding = self._binding(key)
                if binding.provider:
                    value = self.get(binding.factory).get()
                else:
                    value = self.construct(binding.factory)
                if not binding.singleton:
                    return value
            self._instances[key] = value
            return value
        finally:
            self._resolving.pop()
