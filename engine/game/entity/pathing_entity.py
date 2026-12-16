"""Lifecycle of the single active script on a pathing entity."""
from dataclasses import dataclass, field

from engine.coroutine.game_coroutine import GameCoroutine
from engine.game.entity.player.protected_access_lost_exception import ProtectedAccessLostException


@dataclass
class PathingEntity:
    active_coroutine: GameCoroutine | None = field(default=None, init=False, repr=False, compare=False)

    def destroy(self):
        cancel_active_coroutine(self)


def launch(entity, block, *, coroutine=None):
    cancel_active_coroutine(entity)
    if coroutine is None:
        coroutine = GameCoroutine()
    coroutine.start(block)
    if coroutine.is_suspended:
        entity.active_coroutine = coroutine
    return coroutine


def launch_beside(entity, block):
    """Only the main script can remain suspended across cycles."""
    coroutine = GameCoroutine()
    coroutine.start(block)
    if coroutine.is_suspended:
        coroutine.cancel()
        return False
    return True


def advance_active_coroutine(entity):
    _run_active(entity, GameCoroutine.advance)


def resume_active_coroutine(entity, value):
    _run_active(entity, GameCoroutine.resume_with, value)


def _run_active(entity, operation, *args):
    active = getattr(entity, "active_coroutine", None)
    if active is None:
        return
    try:
        operation(active, *args)
    except ProtectedAccessLostException:
        pass
    finally:
        # A continuation can launch another dialog before it returns.
        if active.is_idle and entity.active_coroutine is active:
            entity.active_coroutine = None


def cancel_active_coroutine(entity):
    active = getattr(entity, "active_coroutine", None)
    if active is not None:
        active.cancel()
        if entity.active_coroutine is active:
            entity.active_coroutine = None
