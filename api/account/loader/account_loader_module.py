from api.account.loader.account_loader import AccountLoader


class AccountLoaderModule:
    @staticmethod
    def bind(bindings):
        bindings.bind(AccountLoader, AccountLoader)
