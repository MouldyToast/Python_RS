import config

from api.account.character.character_applier import CharacterApplier
from api.account.character.character_repository import CharacterRepository
from api.account.character.main.character_account_applier import CharacterAccountApplier
from api.account.character.persistence_registry import PersistenceRegistry
from api.account.character.stats.character_stat_applier import CharacterStatApplier


class CharacterModule:
    @staticmethod
    def bind(bindings):
        bindings.bind(CharacterRepository, lambda: CharacterRepository(config.SAVES_DIR))
        bindings.bind(CharacterAccountApplier, CharacterAccountApplier)
        bindings.bind(CharacterStatApplier, CharacterStatApplier)
        bindings.bind(CharacterApplier, CharacterApplier)
        bindings.bind(PersistenceRegistry, PersistenceRegistry)
