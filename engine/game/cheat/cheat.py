from dataclasses import dataclass


@dataclass(frozen=True)
class Cheat:
    player: object
    command: str
    args: list[str]
