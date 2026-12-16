from api.account.saver.account_saving_service import AccountSavingService


class AccountSavingModule:
    @staticmethod
    def bind(bindings):
        bindings.bind(AccountSavingService, AccountSavingService)
