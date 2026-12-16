from enum import Enum


class WorldType(Enum):
    MAIN = "main", "Main"
    TWISTED_LEAGUE = "twisted_league", "Twisted League"
    TRAILBLAZER_LEAGUE = "trailblazer_league", "Trailblazer League"
    SHATTERED_RELICS_LEAGUE = "shattered_relics_league", "Shattered Relics League"
    TRAILBLAZER_RELOADED_LEAGUE = "trailblazer_reloaded_league", "Trailblazer Reloaded League"
    RAGING_ECHOES_LEAGUE = "raging_echoes_league", "Raging Echoes League"
    GRIDMASTER = "gridmaster", "Gridmaster"

    def __init__(self, key, label):
        self.key = key
        self.label = label

    @property
    def is_league(self):
        return self not in (self.MAIN, self.GRIDMASTER)

    @property
    def is_seasonal_event(self):
        return self is not self.MAIN

    @classmethod
    def by_key_or_null(cls, key):
        return cls.__members__.get(key.strip().upper())

    @classmethod
    def label_of(cls, key):
        resolved = cls.by_key_or_null(key)
        return resolved.label if resolved else key

    @classmethod
    def supported_from(cls, configured):
        served = []
        for entry in configured:
            key = entry.strip()
            if not key:
                continue
            mode = cls.by_key_or_null(key)
            if mode is None:
                known = ", ".join(item.key for item in cls)
                raise ValueError(f"Unknown world-types entry in game.yml {key!r}. Known modes include {known}")
            if mode not in served:
                served.append(mode)
        return served or [cls.DEFAULT]


WorldType.DEFAULT = WorldType.MAIN
WorldType.SEASONAL_EVENTS = tuple(mode for mode in WorldType if mode.is_seasonal_event)
