"""One application graph per world. Resolve constructors only after all modules bind."""
from inspect import signature, Parameter
from typing import get_type_hints


def inject(cls):
    """Allow unscoped constructor injection unless a module binds a specific lifetime."""
    cls.__inject__ = True
    return cls


class Injector:
    def __init__(self):
        self._providers = {}
        self._instances = {}
        self._sets = {}
        self._resolving = []

    def _check(self, key):
        if key in self._providers or key in self._instances or key in self._sets:
            raise ValueError(f"Duplicate binding for {key}")

    def bind_instance(self, key, instance):
        self._check(key)
        self._instances[key] = instance

    def bind(self, key, provider):
        self._check(key)
        self._providers[key] = provider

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
        if implementation not in self._providers and implementation not in self._instances:
            self.bind(implementation, implementation)
        members.append(implementation)

    def construct(self, provider):
        required = [p for p in signature(provider).parameters.values()
                    if p.default is Parameter.empty and p.kind in
                    (Parameter.POSITIONAL_OR_KEYWORD, Parameter.KEYWORD_ONLY)]
        if not required:
            return provider()
        constructor = provider.__init__ if isinstance(provider, type) else provider
        hints = get_type_hints(constructor, include_extras=True)
        return provider(**{p.name: self.get(hints[p.name]) for p in required})

    def get(self, key):
        if key in self._instances:
            return self._instances[key]
        if key in self._resolving:
            raise ValueError(f"Circular binding: {self._resolving} -> {key}")
        self._resolving.append(key)
        try:
            if key in self._sets:
                value = [self.get(cls) for cls in self._sets[key]]
            elif key in self._providers:
                value = self.construct(self._providers[key])
            elif isinstance(key, type) and vars(key).get("__inject__"):
                return self.construct(key)
            else:
                raise LookupError(f"Missing binding for {key}")
            self._instances[key] = value
            return value
        finally:
            self._resolving.pop()
