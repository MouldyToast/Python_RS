from typing import Protocol


class NpcDamageContributor(Protocol):
    def on_player_damage_npc(self, npc, player, damage: int) -> None: ...
