from collections.abc import Set
from dataclasses import dataclass
import tomllib

from third_party import tomli_w

from api.parsers.jackson.object_mapper import Module, ObjectMapper
from engine.module.injector import Provider, inject


@inject
@dataclass(frozen=True, slots=True)
class ObjectMapperProvider(Provider[ObjectMapper]):
    jackson_modules: Set[Module]

    def get(self) -> ObjectMapper:
        return ObjectMapper(tomllib.loads, tomli_w.dumps, self.jackson_modules)
