"""Movement input shared by gameplay and the native client."""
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
