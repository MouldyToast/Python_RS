from dataclasses import dataclass

from api.account.character.character_data_stage import CharacterDataStage
from central_common.central.account.account_data import AccountData


@dataclass(frozen=True, slots=True)
class CharacterAccountLoginSegment(CharacterDataStage.Segment):
    wrapped: AccountData
