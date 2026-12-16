"""OpenRune NpcDeathKillHook and NpcDeathDropHook, scoped to one world."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class NpcDeathKillContext:
    hero: object
    npc: object
    defs: object
    drop_coords: tuple[int, int]


@dataclass(frozen=True)
class NpcDeathDropContext:
    hero: object
    drop_type: int
    count: int
    drop_coords: tuple[int, int]


class NpcDeathKillHook(Protocol):
    priority: int = 0

    def on_kill(self, context: NpcDeathKillContext) -> None: ...


class NpcDeathDropHook(Protocol):
    def try_consume(self, context: NpcDeathDropContext) -> bool: ...

    def suppresses_drop_table(self, context: NpcDeathKillContext) -> bool:
        return False


class NpcKillExtraDrops(Protocol):
    def drops(self, player, npc) -> list[tuple[int, int]]: ...


class NpcDeathHooks:
    def __init__(self):
        self._kill_hooks: list[NpcDeathKillHook] = []
        self.drop_hooks: list[NpcDeathDropHook] = []
        self.extra_drops: list[NpcKillExtraDrops] = []

    def add_kill_hook(self, hook: NpcDeathKillHook):
        self._kill_hooks.append(hook)
        self._kill_hooks.sort(key=lambda h: h.priority, reverse=True)

    def on_kill(self, context):
        for hook in self._kill_hooks:
            hook.on_kill(context)
