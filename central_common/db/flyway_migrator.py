"""Python boundary to dev.or2:central-common's published Flyway implementation."""
from central_common.runtime import central_object


class FlywayMigrator:
    @staticmethod
    def migrate(jdbc_url, user, password):
        migrator = central_object("dev.or2.central.db.FlywayMigrator")
        migrator.migrate(jdbc_url, user, password)

    @staticmethod
    def migrate_world_types(jdbc_url, user, password, world_types):
        from jpype import JClass

        migrator = central_object("dev.or2.central.db.FlywayMigrator")
        modes = JClass("java.util.ArrayList")(world_types)
        migrator.migrateWorldTypes(jdbc_url, user, password, modes)
