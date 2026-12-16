import logging
import shlex

from api.player_output.output import _msg
from engine.game.cheat.cheat_command_map import CheatCommandMap

logger = logging.getLogger("rsprox.input")


class ClientCheatHandler:
    def __init__(self, commands: CheatCommandMap):
        self.commands = commands

    def handle(self, player, message):
        line = message.command.strip()
        if not line:
            return
        logger.info("[%s] ::%s", player.username, line)
        try:
            word, *args = shlex.split(line)
        except ValueError:
            word, *args = line.split()
        command = word.lower()
        if not self.commands.execute(player, command, args):
            _msg(player, f"Unknown command: {command} - try ::help")
