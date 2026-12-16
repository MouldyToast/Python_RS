from api.parsers.jackson.jackson_codecs import JacksonCodecs
from api.parsers.jackson.object_mapper import Module


class JacksonModule:
    @staticmethod
    def bind(bindings):
        bindings.add_set_binding(Module, JacksonCodecs, singleton=False)
