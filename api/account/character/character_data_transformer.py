from dataclasses import dataclass
from typing import Generic, TYPE_CHECKING, TypeVar

from api.account.character.character_data_stage import CharacterDataStage

if TYPE_CHECKING:
    from api.player.player import Player


T = TypeVar("T", bound=CharacterDataStage.Segment)


@dataclass(frozen=True, slots=True)
class CharacterDataTransformer(Generic[T]):
    applier: CharacterDataStage.Applier[T]
    data: T

    def apply(self, player: "Player") -> None:
        self.applier.apply(player, self.data)
