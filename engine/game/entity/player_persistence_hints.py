"""Scope persistence-relevant mutations to the player being processed."""
from contextlib import contextmanager
from contextvars import ContextVar


class PlayerPersistenceHints:
    _active_player = ContextVar("active_player", default=None)

    @classmethod
    @contextmanager
    def enter(cls, player):
        token = cls._active_player.set(player)
        try:
            yield
        finally:
            cls._active_player.reset(token)

    @classmethod
    def active_or_null(cls):
        return cls._active_player.get()
