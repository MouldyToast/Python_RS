from collections.abc import Callable
from dataclasses import dataclass

from engine.game.cheat.cheat import Cheat


@dataclass(frozen=True)
class CheatHandler:
    desc: str
    action: Callable[[Cheat], None]
    registrant: object
    name: str
    usage: str = ""
    aliases: tuple[str, ...] = ()
