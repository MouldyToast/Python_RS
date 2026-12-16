class EngineQueueCache:
    """Per-world flags for registered queue scripts, independent of pending player work."""

    def __init__(self):
        self._labelled = {}
        self._defaults = {}

    def add_labelled(self, queue_type, label, loader=None):
        self._labelled[(queue_type << 32) | label] = loader

    def add_default(self, queue_type, loader=None):
        self._defaults[queue_type] = loader

    def has_script(self, queue_type, label=None):
        if label is None:
            return queue_type in self._defaults
        return ((queue_type << 32) | label) in self._labelled

    def has_label_script(self, queue):
        return self.has_script(queue.type, queue.label)

    def has_default_script(self, queue):
        return self.has_script(queue.type)

    def remove_by_loader(self, loader):
        count = 0
        for table in (self._labelled, self._defaults):
            keys = [key for key, owner in table.items() if owner is loader]
            for key in keys:
                del table[key]
            count += len(keys)
        return count
