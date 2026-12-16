from api.parsers.jackson.jackson_module import JacksonModule
from api.parsers.json.json_module import JsonModule
from api.parsers.toml.toml_module import TomlModule


class ParserModule:
    @staticmethod
    def bind(bindings):
        JacksonModule.bind(bindings)
        JsonModule.bind(bindings)
        TomlModule.bind(bindings)
