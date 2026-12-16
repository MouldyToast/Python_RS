from collections.abc import Sequence
from dataclasses import dataclass
from typing import TypeVar

from api.account.character.character_data_stage import CharacterDataStage
from api.account.character.character_data_transformer import CharacterDataTransformer
from central_common.central.account.account_data import AccountData


T = TypeVar("T", bound=CharacterDataStage.Segment)


@dataclass(frozen=True, slots=True)
class CharacterMetadataList(Sequence[CharacterDataTransformer]):
    account_data: AccountData
    transformers: list[CharacterDataTransformer]

    @property
    def character_id(self) -> int:
        return self.account_data.character_data.character_id

    def __len__(self):
        return len(self.transformers)

    def __getitem__(self, index):
        return self.transformers[index]

    def add(self, applier: CharacterDataStage.Applier[T], segment: T) -> None:
        self.transformers.append(CharacterDataTransformer(applier, segment))
