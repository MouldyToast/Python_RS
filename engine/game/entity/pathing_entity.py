"""Lifecycle of the single active script on a pathing entity."""
from engine.coroutine.game_coroutine import GameCoroutine
from engine.game.entity.player.protected_access_lost_exception import ProtectedAccessLostException


def launch(entity, block):
    cancel_active_coroutine(entity)
    coroutine = GameCoroutine()
    coroutine.start(block)
    if coroutine.is_suspended:
        entity.active_coroutine = coroutine
    return coroutine


def resume_active_coroutine(entity, value):
    active = getattr(entity, "active_coroutine", None)
    if active is None:
        return
    try:
        active.resume_with(value)
    except ProtectedAccessLostException:
        pass
    finally:
        # A continuation can launch another dialog before it returns.
        if not active.is_suspended and entity.active_coroutine is active:
            entity.active_coroutine = None


def cancel_active_coroutine(entity):
    active = getattr(entity, "active_coroutine", None)
    if active is not None and active.is_suspended:
        entity.active_coroutine = None
        active.cancel()
