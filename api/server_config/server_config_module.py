from dataclasses import dataclass
from pathlib import Path

from api.server_config.server_config import ServerConfig
from api.server_config.server_config_loader import ServerConfigLoader
from engine.module.injector import Provider, inject


class ServerConfigModule:
    @staticmethod
    def bind(bindings):
        bindings.bind(ServerConfigLoader, ServerConfigLoader)
        bindings.bind_provider(ServerConfig, ServerConfigProvider)


@inject
@dataclass(frozen=True, slots=True)
class ServerConfigProvider(Provider[ServerConfig]):
    loader: ServerConfigLoader

    def get(self) -> ServerConfig:
        return self.loader.load_or_create(Path("game.yml"))
