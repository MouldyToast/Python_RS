import logging

logger = logging.getLogger("rsprox.account")


class AccountSavingService:
    def __init__(self, repository, persistence_registry=None):
        self.repository = repository
        self.persistence_registry = persistence_registry

    def save(self, player):
        try:
            segments = {}
            if self.persistence_registry is not None:
                segments = self.persistence_registry.save_all(player)
            snapshot = player.to_save_dict()
            snapshot.update(segments)
            baseline = getattr(player, "_login_varp_baseline", None)
            if baseline is not None and snapshot["varps"] is not None:
                snapshot["varps"] = {
                    key: value for key, value in snapshot["varps"].items()
                    if baseline.get(key) != value
                }
            password_hash = getattr(player, "password_hash", None)
            if password_hash:
                snapshot["password_hash"] = password_hash
            self.repository.save(player.username, snapshot)
            logger.info("Saved '%s'", player.username)
            return True
        except Exception:
            logger.exception("Save failed for '%s'", getattr(player, "username", "?"))
            return False
