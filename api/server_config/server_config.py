"""World configuration read from game.yml."""
from dataclasses import dataclass, fields
import json
from pathlib import Path
import re


with Path(__file__).resolve().parents[2].joinpath("web", "game-cache.json").open(encoding="utf-8") as cache_config:
    GAME_CACHE = json.load(cache_config)

CURRENT_REVISION = GAME_CACHE["revision"]


def require_current_revision(revision: int) -> None:
    if revision != CURRENT_REVISION:
        raise ValueError(f"Only game revision {CURRENT_REVISION} is supported (got {revision})")


class _RedactedConfig:
    def __repr__(self):
        parts = []
        for field in fields(self):
            value = getattr(self, field.name)
            if field.name in {"password", "world_key"} and value:
                value = "***"
            if field.name == "jdbc_url":
                value = re.sub(r"(?i)(password=)[^&;]*", r"\g<1>***", value)
                value = re.sub(r"(://[^/@:]+:)[^/@]*@", r"\g<1>***@", value)
            parts.append(f"{field.name}={value}")
        return f"{type(self).__name__}({', '.join(parts)})"


@dataclass(frozen=True, repr=False)
class CentralPostgresYaml(_RedactedConfig):
    jdbc_url: str = ""
    user: str = "openrune"
    password: str = "openrune"
    pool_size: int = 10
    embedded_pgdata_dir: str = ".data/postgres"


@dataclass(frozen=True, repr=False)
class OpenRuneCentralGameConfig(_RedactedConfig):
    same_instance: bool = False
    http_port: int = 8080
    host: str = ""
    link_port: int = 9091
    world_key: str = ""
    postgres: CentralPostgresYaml | None = None


@dataclass(frozen=True, repr=False)
class PostgresDbYaml(_RedactedConfig):
    jdbc_url: str = ""
    user: str = "openrune"
    password: str = "openrune"


@dataclass(frozen=True)
class GameDatabaseYaml:
    postgres: PostgresDbYaml | None = None


@dataclass(frozen=True)
class QuestRequirementsYaml:
    mode: str = "assume-completed"
    virtual_completions: frozenset[str] = frozenset()
    virtual_lines: frozenset[str] = frozenset()


@dataclass(frozen=True)
class DropRatesYaml:
    multiplier: float = 1.0


@dataclass(frozen=True)
class ClueScrollsYaml:
    base_capacity: int = 2


@dataclass(frozen=True)
class GravestonesYaml:
    enabled: bool = True


@dataclass(frozen=True)
class RunEnergyYaml:
    drain_denominator: int = 1
    infinite: bool = False


@dataclass(frozen=True)
class GameplayConfig:
    quest_requirements: QuestRequirementsYaml = QuestRequirementsYaml()
    drop_rates: DropRatesYaml = DropRatesYaml()
    clue_scrolls: ClueScrollsYaml = ClueScrollsYaml()
    level_up_popups: bool = False
    idle_logout: bool = True
    home_teleport_cooldown: int = 30
    random_events: bool = True
    gravestones: GravestonesYaml = GravestonesYaml()
    bots_enabled: bool = True
    run_energy: RunEnergyYaml = RunEnergyYaml()
    farming_growth_rate: int = 1


@dataclass(frozen=True)
class ServerConfig:
    name: str
    game_port: int
    revision: int
    environment: str
    world: int
    world_types: tuple[str, ...] = ()
    gameplay: GameplayConfig = GameplayConfig()
    database: GameDatabaseYaml | None = None
    central: OpenRuneCentralGameConfig | None = None
    login_timing_logs: bool = False
    social_pm_trace_logs: bool = False
