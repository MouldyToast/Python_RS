from __future__ import annotations

from typing import Protocol, TYPE_CHECKING, TypeVar

from api.db.database_connection import DatabaseConnection

if TYPE_CHECKING:
    from api.account.character.character_metadata_list import CharacterMetadataList
    from api.player.player import Player


_Segment = TypeVar("_Segment", bound="CharacterDataStage.Segment", contravariant=True)


class CharacterDataStage:
    class Segment:
        """One component of character state loaded before admission."""
        __slots__ = ()

    class Pipeline(Protocol):
        def append(self, connection: DatabaseConnection, metadata: CharacterMetadataList) -> None: ...

        def capture(self, player: Player) -> CharacterDataStage.Save:
            """Capture detached state on the game thread at the end of the tick."""
            ...

    class Save(Protocol):
        def save(self, connection: DatabaseConnection, character_id: int) -> None: ...

    class Applier(Protocol[_Segment]):
        def apply(self, player: Player, data: _Segment) -> None: ...
