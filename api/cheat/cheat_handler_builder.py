import inspect
import logging
from dataclasses import dataclass

from api.player_output.output import _msg
from engine.game.cheat.cheat_handler import CheatHandler

logger = logging.getLogger("rsprox.commands")


class CommandError(Exception):
    """Show an invalid argument message and the command's usage."""


@dataclass(frozen=True)
class CheatHandlerBuilder:
    name: str
    usage: str = ""
    desc: str = ""
    aliases: tuple[str, ...] = ()

    def build(self, fn, server):
        def action(cheat):
            try:
                fn(cheat.player, server, cheat.args)
            except CommandError as error:
                _msg(cheat.player, str(error))
                if self.usage:
                    _msg(cheat.player, f"Usage: ::{self.name} {self.usage}")
            except Exception:
                logger.exception("[%s] ::%s failed", cheat.player.username, cheat.command)
                _msg(cheat.player, f"Command '{cheat.command}' failed - see server log.")

        return CheatHandler(self.desc, action, inspect.getmodule(fn), self.name,
                            self.usage, self.aliases)


def command(name, usage="", help="", aliases=()):
    """Declare a command without mutating a live world's registrations."""
    def declare(fn):
        fn.cheat_builder = CheatHandlerBuilder(name, usage, help, tuple(aliases))
        return fn
    return declare
