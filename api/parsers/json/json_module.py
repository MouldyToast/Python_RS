from typing import Annotated

from api.parsers.jackson.object_mapper import Module, ObjectMapper
from api.parsers.json.json import Json
from api.parsers.json.object_mapper_provider import ObjectMapperProvider


class JsonModule:
    @staticmethod
    def bind(bindings):
        bindings.bind_provider(Annotated[ObjectMapper, Json], ObjectMapperProvider)
        bindings.new_set_binding(Module)
