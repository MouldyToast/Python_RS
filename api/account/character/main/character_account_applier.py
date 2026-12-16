"""Apply the standalone account identity before choosing a session slot."""
from api.account.character.character_data import CharacterAccountLoginSegment
from api.cache.cache_store import name_hash
from api.player.player import Player


class CharacterAccountApplier:
    def apply(self, player: Player, data: CharacterAccountLoginSegment) -> None:
        # Standalone saves are one character per account.
        player.account_id = player.character_id = data.character_id
        player.user_id = data.character_id
        player.account_hash = (player.account_id << 32) | player.character_id
        player.user_hash = name_hash(data.account_name)
        player.uuid = player.observer_uuid = player.character_id
        player.username = data.account_name
