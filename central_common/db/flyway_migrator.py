"""Python boundary to dev.or2:central-common's published Flyway implementation."""
from threading import Lock


class FlywayMigrator:
    _startup_lock = Lock()

    @classmethod
    def _instance(cls):
        import jpype

        with cls._startup_lock:
            if not jpype.isJVMStarted():
                jpype.startJVM()
        return jpype.JClass("dev.or2.central.db.FlywayMigrator").INSTANCE

    @classmethod
    def migrate(cls, jdbc_url, user, password):
        cls._instance().migrate(jdbc_url, user, password)

    @classmethod
    def migrate_world_types(cls, jdbc_url, user, password, world_types):
        from jpype import JClass

        migrator = cls._instance()
        modes = JClass("java.util.ArrayList")(world_types)
        migrator.migrateWorldTypes(jdbc_url, user, password, modes)
