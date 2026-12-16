# OpenRune-Server: api/net/src/main/kotlin/org/rsmod/api/net/rsprot/handlers/CloseModalHandler.kt
class CloseModalHandler:
    @staticmethod
    def handle(player):
        player.ui.close_modal = True
