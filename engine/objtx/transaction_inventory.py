from engine.game.inv import Inv


class TransactionInventory:
    """Stage writes separately so a failed operation leaves dirty slots untouched."""

    def __init__(self, inventory):
        self.inventory = inventory
        self.staged = Inv(inventory.inv_id, inventory.size, inventory.stack, inventory.scope)
        self.staged.slots[:] = inventory.slots

    def commit(self):
        for slot in self.staged.modified:
            self.inventory[slot] = self.staged[slot]
