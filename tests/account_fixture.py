"""Construct the loader with isolated character segment fixtures."""
from api.account.character.character_applier import CharacterApplier
from api.account.character.stats.character_stat_applier import CharacterStatApplier
from api.account.character.main.character_account_applier import CharacterAccountApplier
from api.account.character.persistence_registry import PersistenceRegistry
from api.account.loader.account_loader import AccountLoader


def account_loader(repository, persistence_registry=None):
    registry = persistence_registry if persistence_registry is not None else PersistenceRegistry()
    return AccountLoader(repository, CharacterApplier(CharacterStatApplier()), CharacterAccountApplier(), registry)
