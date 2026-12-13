"""Decoded input messages shared by the protocol and gameplay."""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MoveGameClick:
    x: int
    z: int
    key_combination: int


@dataclass(frozen=True, slots=True)
class MoveMinimapClick:
    x: int
    z: int
    key_combination: int


@dataclass(frozen=True, slots=True)
class ClickWorldMap:
    x: int
    z: int
    level: int


@dataclass(frozen=True, slots=True)
class Teleport:
    x: int
    z: int
    oculus_sync_value: int
    level: int


@dataclass(frozen=True, slots=True)
class MessagePublic:
    type: int
    colour: int
    effect: int
    message: str
    pattern: bytes | None
    clan_type: int | None


@dataclass(frozen=True, slots=True)
class ClientCheat:
    command: str
    autocomplete: bool
