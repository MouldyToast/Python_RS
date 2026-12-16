"""Type-directed Python mapping shared by the JSON and TOML providers."""
from collections.abc import Mapping
from dataclasses import fields, is_dataclass, MISSING
from enum import Enum
from pathlib import Path
import re
from typing import Any, get_args, get_origin, get_type_hints

from api.parsers.jackson.jackson_codec import JacksonCodec


class Module:
    def __init__(self):
        self.codecs = {}

    def register_codec(self, codec: JacksonCodec):
        self.codecs[codec.type] = codec


def _snake_case(name):
    return re.sub(r"(?<=[a-z0-9])([A-Z])", r"_\1", name).lower()


class ObjectMapper:
    def __init__(self, loads, dumps, modules):
        self._loads = loads
        self._dumps = dumps
        self._codecs = {}
        for module in modules:
            self._codecs.update(module.codecs)

    def write_value_as_string(self, value) -> str:
        return self._dumps(self._encode(value))

    def read_value(self, value: str | Path, target):
        if isinstance(value, Path):
            value = value.read_text(encoding="utf-8")
        return self._decode(self._loads(value), target)

    def _encode(self, value):
        codec = self._codecs.get(type(value))
        if codec:
            return codec.serialize(value)
        if is_dataclass(value):
            value = {_snake_case(f.name): getattr(value, f.name) for f in fields(value)}
        if isinstance(value, Mapping):
            return {str(k): self._encode(v) for k, v in value.items() if v is not None}
        if isinstance(value, (list, tuple, set, frozenset)):
            return [self._encode(v) for v in value]
        if isinstance(value, Enum):
            return value.name
        return value

    def _decode(self, value, target):
        if target in (Any, object):
            return value
        args = get_args(target)
        if type(None) in args:
            if value is None:
                return None
            inner, = (item for item in args if item is not type(None))
            return self._decode(value, inner)
        codec = self._codecs.get(target)
        if codec:
            return codec.deserialize(value)
        origin = get_origin(target) or target
        if is_dataclass(target) and isinstance(value, dict):
            schema = {_snake_case(f.name): f for f in fields(target) if f.init}
            extra = value.keys() - schema.keys()
            if extra:
                raise ValueError(f"Unknown {target.__name__} fields: {sorted(extra)}")
            hints = get_type_hints(target)
            result = {}
            for name, field in schema.items():
                kind = hints[field.name]
                if name in value:
                    result[field.name] = self._decode(value[name], kind)
                elif field.default is MISSING and field.default_factory is MISSING:
                    if type(None) not in get_args(kind):
                        raise ValueError(f"Missing {target.__name__} field {name}")
                    result[field.name] = None
            return target(**result)
        if origin in (list, tuple, set, frozenset) and isinstance(value, list):
            if origin is tuple and args and args[-1] is not Ellipsis:
                return tuple(self._decode(item, kind) for item, kind in zip(value, args, strict=True))
            kind = args[0] if args else Any
            return origin(self._decode(item, kind) for item in value)
        if origin in (dict, Mapping) and isinstance(value, dict):
            key, kind = args or (str, Any)
            return {k if key in (str, Any) else key(k): self._decode(v, kind) for k, v in value.items()}
        if isinstance(target, type) and issubclass(target, Enum):
            return target[value]
        if target is float and type(value) is int:
            return float(value)
        if type(value) is target:
            return value
        raise ValueError(f"Cannot map {type(value).__name__} to {target}")
