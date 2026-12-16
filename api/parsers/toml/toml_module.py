from typing import Annotated

from api.parsers.jackson.object_mapper import Module, ObjectMapper
from api.parsers.toml.toml import Toml
from api.parsers.toml.object_mapper_provider import ObjectMapperProvider


class TomlModule:
    @staticmethod
    def bind(bindings):
        bindings.bind_provider(Annotated[ObjectMapper, Toml], ObjectMapperProvider)
        bindings.new_set_binding(Module)
