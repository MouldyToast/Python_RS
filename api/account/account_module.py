from api.account.character.character_module import CharacterModule
from api.account.loader.account_loader_module import AccountLoaderModule
from api.account.saver.account_saving_module import AccountSavingModule


class AccountModule:
    @staticmethod
    def bind(bindings):
        CharacterModule.bind(bindings)
        AccountLoaderModule.bind(bindings)
        AccountSavingModule.bind(bindings)
