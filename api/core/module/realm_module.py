from dataclasses import dataclass

from api.realm.realm import Realm
from api.server_config.server_config import ServerConfig
from engine.module.injector import Provider, inject


class RealmModule:
    @staticmethod
    def bind(bindings):
        bindings.bind_provider(Realm, RealmProvider)


@inject
@dataclass(frozen=True, slots=True)
class RealmProvider(Provider[Realm]):
    config: ServerConfig

    def get(self) -> Realm:
        return Realm(str(self.config.world))
