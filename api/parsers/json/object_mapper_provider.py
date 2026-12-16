from collections.abc import Set
from dataclasses import dataclass
from functools import partial
import json

from api.parsers.jackson.object_mapper import Module, ObjectMapper
from engine.module.injector import Provider, inject


@inject
@dataclass(frozen=True, slots=True)
class ObjectMapperProvider(Provider[ObjectMapper]):
    jackson_modules: Set[Module]

    def get(self) -> ObjectMapper:
        return ObjectMapper(json.loads, partial(json.dumps, ensure_ascii=False, separators=(",", ":")), self.jackson_modules)
