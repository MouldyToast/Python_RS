from collections.abc import Callable
from dataclasses import dataclass, field

from engine.objtx.transaction_inventory import TransactionInventory


@dataclass
class TransactionResultList:
    inventories: tuple[TransactionInventory, ...]
    success: bool
    commit_interceptor: Callable | None = None
    committed: bool = field(default=False, init=False)

    def commit_all(self):
        if not self.success or self.committed:
            raise RuntimeError("Transaction failed or already committed")
        if self.commit_interceptor is None:
            self._commit()
        else:
            self.commit_interceptor(self.inventories, self._commit)

    def _commit(self):
        for inventory in self.inventories:
            inventory.commit()
        self.committed = True
