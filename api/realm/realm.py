from dataclasses import dataclass

from engine.map.coord_grid import CoordGrid


@dataclass(frozen=True, slots=True)
class RealmConfig:
    id: int
    login_message: str | None
    login_broadcast: str | None
    base_xp_rate: float
    global_xp_rate: float
    spawn_coord: CoordGrid
    respawn_coord: CoordGrid
    dev_mode: bool
    require_registration: bool
    auto_assign_display_names: bool


class Realm:
    def __init__(self, name: str):
        self.name = name
        self._mutable_config = None

    @property
    def config(self) -> RealmConfig:
        if self._mutable_config is None:
            raise RuntimeError("Realm config has not been initialized yet.")
        return self._mutable_config

    def update_config(self, config: RealmConfig):
        self._mutable_config = config
