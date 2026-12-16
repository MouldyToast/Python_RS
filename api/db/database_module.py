from api.db.jdbc.game_database_module import GameDatabaseModule


class DatabaseModule:
    @staticmethod
    def bind(bindings):
        GameDatabaseModule.bind(bindings)
