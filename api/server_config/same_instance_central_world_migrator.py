import logging


class SameInstanceCentralWorldMigrator:
    LEGACY_DEFAULT_WORLD = 1

    @classmethod
    def migrate_if_needed(cls, game_yml, example_yml, mapper):
        if not game_yml.exists() or not example_yml.exists():
            return
        try:
            game = mapper.read(game_yml)
            if not game.central or not game.central.same_instance or game.world != cls.LEGACY_DEFAULT_WORLD:
                return
            target = mapper.read(example_yml).world
        except (ValueError, OSError):
            return
        if target != game.world:
            mapper.update_world(game_yml, target)
            logging.getLogger(__name__).info("Migrated %s from world %d to %d", game_yml, game.world, target)
